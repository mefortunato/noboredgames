"""Minimal in-memory mock of the Etsy Open API v3 endpoints etsy_publish.py uses.

Run: python3 tests/mock_etsy.py 8765
Then: ETSY_API_BASE=http://127.0.0.1:8765 python3 etsy_publish.py ...

Fault injection (env): MOCK_FAIL_FILE_UPLOADS=N makes the first N file uploads return 400;
MOCK_EXPIRE_FIRST=1 rejects the first authed call with 401.
"""
import json
import os
import re
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEY = "testkey:testsecret"
state = {"token": "u1.access0", "refresh": "u1.refresh0", "n_refresh": 0, "next_id": 1000,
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
            if f.get("refresh_token") != state["refresh"] or f.get("client_id") != "testkey":
                return self.send(400, {"error": "invalid_grant"})
            state["n_refresh"] += 1
            state["token"] = f"u1.access{state['n_refresh']}"
            state["refresh"] = f"u1.refresh{state['n_refresh']}"
            return self.send(200, {"access_token": state["token"], "refresh_token": state["refresh"],
                                   "expires_in": 3600, "token_type": "Bearer"})
        if p == "/_mock/state":
            return self.send(200, {k: v for k, v in state.items()})
        if not self.authed():
            return
        A = "/v3/application"
        if p == A + "/users/me":
            return self.send(200, {"user_id": 1, "shop_id": 42})
        m = re.fullmatch(A + r"/shops/42/listings", p)
        if m and method == "GET":
            res = [l for l in state["listings"].values() if l["state"] == q.get("state", ["active"])[0]]
            return self.send(200, {"count": len(res), "results": res})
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
            L = state["listings"][int(m.group(1))]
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
