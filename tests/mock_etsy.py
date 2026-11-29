"""Minimal in-memory mock of the Etsy Open API v3 endpoints etsy_publish.py uses.

Run: python3 tests/mock_etsy.py 8765
Then: ETSY_API_BASE=http://127.0.0.1:8765 python3 etsy_publish.py ...

Token behaviour (env): every refresh returns a NEW refresh token, like Etsy.
  MOCK_ROTATE_STRICT=0 (default): every refresh token ever issued keeps working.
  MOCK_ROTATE_STRICT=1: only the newest refresh token works; using one revokes it (a strict server).
The initial refresh token is u1.refresh0; anything never issued gets invalid_grant.

Fault injection (env): MOCK_FAIL_FILE_UPLOADS=N makes the first N file uploads return 400;
MOCK_EXPIRE_FIRST=1 rejects the first authed call with 401.
MOCK_NO_SHOPS_R=1: the token lacks shops_r (refresh reports it; users/me and listings get Etsy's 401).
MOCK_STRIP_AUTH=1: the refresh grants every scope, but every application call gets that same 401,
as if a proxy dropped the Authorization header. MOCK_SCOPE overrides the scope the refresh reports
(empty: none reported).

Test helpers (no auth): GET /_mock/state; POST /_mock/seed with JSON
{"title", "state": "draft"|"active", "images": n, "files": ["name.pdf", ...], "type"} creates a
listing directly (e.g. a half-uploaded draft) and returns its id.
"""
import html
import json
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "testkey:testsecret"
STRICT = os.environ.get("MOCK_ROTATE_STRICT", "0") == "1"
STATES = {"active", "inactive", "sold_out", "draft", "expired"}
state = {"token": "u1.access0", "refresh": "u1.refresh0", "valid_refresh": ["u1.refresh0"],
         "strict": STRICT, "n_refresh": 0, "next_id": 1000,
         "listings": {}, "fail_files": int(os.environ.get("MOCK_FAIL_FILE_UPLOADS", "0")),
         "expire_first": os.environ.get("MOCK_EXPIRE_FIRST") == "1", "calls": []}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def parsed(self, raw):
        ct = self.headers.get("Content-Type", "")
        if ct.startswith("application/json"):
            return json.loads(raw)
        if ct.startswith("application/x-www-form-urlencoded"):
            return {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode()).items()}
        if ct.startswith("multipart/form-data"):
            out = {}
            for m in re.finditer(rb'name="([^"]+)"(?:; filename="([^"]+)")?\r\n(?:Content-Type: [^\r]+\r\n)?\r\n',
                                 raw):
                name, fn = m.group(1).decode(), m.group(2)
                if fn:
                    out[name] = fn.decode()
                else:
                    end = raw.index(b"\r\n--", m.end())
                    out[name] = raw[m.end():end].decode()
            return out
        return {}

    def authed(self):
        if self.headers.get("x-api-key") != KEY:
            self.send(403, {"error": "bad x-api-key"})
            return False
        if state["expire_first"]:
            state["expire_first"] = False
            self.send(401, {"error": "invalid_token"})
            return False
        if self.headers.get("Authorization") != f"Bearer {state['token']}":
            self.send(401, {"error": "invalid_token"})
            return False
        return True

    def route(self, method):
        u = urllib.parse.urlparse(self.path)
        p, q = u.path, urllib.parse.parse_qs(u.query)
        raw = self.body()
        state["calls"].append(f"{method} {p}")
        if p == "/v3/public/oauth/token" and method == "POST":
            f = {k: v[0] for k, v in urllib.parse.parse_qs(raw.decode()).items()}
            if self.headers.get("x-api-key") != KEY:
                return self.send(403, {"error": "invalid_api_key", "error_description": "Invalid API key"})
            if f.get("grant_type") == "authorization_code":  # etsy_login.py; the mock code is "testcode"
                if f.get("code") != "testcode" or not 43 <= len(f.get("code_verifier", "")) <= 128:
                    return self.send(400, {"error": "invalid_grant"})
                state["valid_refresh"].append("u1.login0")
                return self.send(200, {"access_token": state["token"], "refresh_token": "u1.login0",
                                       "expires_in": 3600, "token_type": "Bearer", "scope": "listings_r"})
            if f.get("client_id") != "testkey" or f.get("refresh_token") not in state["valid_refresh"]:
                return self.send(400, {"error": "invalid_grant",
                                       "error_description": "Refresh token is invalid or expired"})
            state["n_refresh"] += 1
            state["token"] = f"u1.access{state['n_refresh']}"
            state["refresh"] = f"u1.refresh{state['n_refresh']}"
            if STRICT:
                state["valid_refresh"] = [state["refresh"]]  # the used one is revoked
            else:
                state["valid_refresh"].append(state["refresh"])
            scope = os.environ.get("MOCK_SCOPE", "listings_r listings_w"
                                   + ("" if os.environ.get("MOCK_NO_SHOPS_R") == "1" else " shops_r"))
            return self.send(200, {"access_token": state["token"], "refresh_token": state["refresh"],
                                   "expires_in": 3600, "token_type": "Bearer", "scope": scope})
        if p == "/_mock/state":
            return self.send(200, {k: v for k, v in state.items()})
        if p == "/_mock/seed" and method == "POST":
            d = json.loads(raw)
            lid = state["next_id"]
            state["next_id"] += 1
            state["listings"][lid] = {
                "listing_id": lid, "state": d.get("state", "draft"), "title": d["title"],
                "type": d.get("type", "download"), "tags": [], "price": 4.5,
                "images": [{"listing_image_id": i + 1, "rank": i + 1, "alt_text": "", "filename": f"seed{i}.jpg"}
                           for i in range(d.get("images", 0))],
                "files": [{"listing_file_id": i + 1, "filename": n, "rank": i + 1}
                          for i, n in enumerate(d.get("files", []))],
                "url": f"https://www.etsy.com/listing/{lid}/mock"}
            return self.send(201, {"listing_id": lid})
        A = "/v3/application"
        if os.environ.get("MOCK_STRIP_AUTH") == "1" and p.startswith(A):
            # Like a proxy that drops Authorization: real Etsy answers as if no token came.
            return self.send(401, {"error": "Access token is required for this request (requires scope: shops_r)."})
        if not self.authed():
            return
        if os.environ.get("MOCK_NO_SHOPS_R") == "1" and (p == A + "/users/me" or p.endswith("/listings")):
            return self.send(401, {"error": "Access token is required for this request (requires scope: shops_r)."})
        if p == A + "/users/me":
            return self.send(200, {"user_id": 1, "shop_id": 42})
        m = re.fullmatch(A + r"/shops/42/listings", p)
        if m and method == "GET":
            # getListingsByShop: state=active (default) | draft | inactive | sold_out | expired.
            # Like Etsy, titles come back HTML-escaped and without images/files.
            want = q.get("state", ["active"])[0]
            if want not in STATES:
                return self.send(400, {"error": f"invalid state {want}"})
            limit, offset = int(q.get("limit", ["25"])[0]), int(q.get("offset", ["0"])[0])
            res = [dict({k: v for k, v in l.items() if k not in ("images", "files")}, title=html.escape(l["title"]))
                   for l in sorted(state["listings"].values(), key=lambda l: l["listing_id"]) if l["state"] == want]
            return self.send(200, {"count": len(res), "results": res[offset:offset + limit]})
        if m and method == "POST":
            d = self.parsed(raw)
            for k in ("quantity", "title", "description", "price", "who_made", "when_made", "taxonomy_id"):
                if k not in d:
                    return self.send(400, {"error": f"missing {k}"})
            lid = state["next_id"]
            state["next_id"] += 1
            L = {"listing_id": lid, "state": "draft", "title": d["title"], "type": d.get("type", "physical"),
                 "tags": d.get("tags"), "price": d["price"], "images": [], "files": [],
                 "url": f"https://www.etsy.com/listing/{lid}/mock"}
            state["listings"][lid] = L
            return self.send(201, {k: v for k, v in L.items() if k not in ("images", "files")})
        m = re.fullmatch(A + r"/shops/42/listings/(\d+)", p)
        if m and method == "PATCH":
            L = state["listings"][int(m.group(1))]
            d = self.parsed(raw)
            if d.get("state") == "active":
                if not L["images"]:
                    return self.send(400, {"error": "listing needs an image"})
                if L["type"] == "download" and not L["files"]:
                    return self.send(400, {"error": "digital listing needs a file"})
            L.update({k: v for k, v in d.items() if k in ("state", "type")})
            return self.send(200, {k: v for k, v in L.items() if k not in ("images", "files")})
        m = re.fullmatch(A + r"/listings/(\d+)", p)
        if m and method == "GET":
            L = state["listings"].get(int(m.group(1)))
            if not L:
                return self.send(404, {"error": "listing not found"})
            out = {k: v for k, v in L.items() if k != "files"}
            if "Images" not in ",".join(q.get("includes", [])):
                out.pop("images")
            return self.send(200, out)
        m = re.fullmatch(A + r"/shops/42/listings/(\d+)/images", p)
        if m and method == "POST":
            L = state["listings"][int(m.group(1))]
            d = self.parsed(raw)
            if "image" not in d:
                return self.send(400, {"error": "no image"})
            L["images"].append({"listing_image_id": len(L["images"]) + 1, "rank": int(d["rank"]),
                                "alt_text": d.get("alt_text"), "filename": d["image"]})
            return self.send(201, L["images"][-1])
        m = re.fullmatch(A + r"/shops/42/listings/(\d+)/files", p)
        if m and method == "POST":
            if state["fail_files"] > 0:
                state["fail_files"] -= 1
                return self.send(400, {"error": "injected file failure"})
            L = state["listings"][int(m.group(1))]
            d = self.parsed(raw)
            if L["type"] != "download":
                return self.send(409, {"error": "listing is not a download"})
            L["files"].append({"listing_file_id": len(L["files"]) + 1, "filename": d["file"], "rank": d["rank"]})
            return self.send(201, L["files"][-1])
        if m and method == "GET":
            L = state["listings"][int(m.group(1))]
            return self.send(200, {"count": len(L["files"]), "results": L["files"]})
        return self.send(404, {"error": f"no route {method} {p}"})

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PATCH(self):
        self.route("PATCH")


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
