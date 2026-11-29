#!/usr/bin/env python3
"""
etsy_publish.py - publish NoBoredGames listing zips LIVE on Etsy (Open API v3).

Built to run inside a Claude Code cloud scheduled task:
  * x-api-key (keystring:shared_secret) is a cloud-environment NETWORK SECRET that the
    agent proxy attaches to requests for api.etsy.com, so it never enters the session.
  * The refresh token comes from $ETSY_REFRESH_TOKEN. Each run refreshes once and keeps the
    access token in memory only. Nothing is written anywhere. If Etsy hands back a different
    refresh token, it is ignored (with a warning): see the README's "Test token rotation".
  * Etsy itself is the record of what was published: before creating a draft, the shop's
    active and draft listings are searched for the same title (case-insensitive). An active
    match is skipped; a draft match is resumed instead of duplicated.

For each zip (layout: listing.json, files_to_upload/, listing_images/):
  validate (the publish gate) -> find by title or createDraftListing (type=download) -> upload
  missing images with alt text -> upload missing digital files -> verify counts -> state=active
  -> verify active.

Environment (cloud environment variables):
  ETSY_KEYSTRING             your app keystring (the public client_id)          (required)
  ETSY_SHOP_ID               numeric shop id                                    (required)
  ETSY_REFRESH_TOKEN         refresh token from an Etsy OAuth login             (required)
  ETSY_REFRESH_TOKEN_ISSUED  YYYY-MM-DD of that login; warns at 80+ days        (optional)
  ETSY_TAXONOMY_ID           seller taxonomy id for the listings                (required to publish)
  ETSY_RETURN_POLICY_ID      optional
  ETSY_SHARED_SECRET         only for testing outside the cloud; normally the proxy adds x-api-key
  ETSY_API_BASE              only for tests (mock server)

Usage:
  python3 etsy_publish.py publish OUTDIR/*.zip [--draft-only] [--dry-run] [--max 7] [--report r.md]
  python3 etsy_publish.py check OUTDIR/*.zip       # validate only, no network
  python3 etsy_publish.py whoami                   # test credentials
  python3 etsy_publish.py taxonomy "Party Games"   # find a taxonomy id
  python3 etsy_publish.py token-test               # one-time: does Etsy invalidate a used refresh token?

A small progress file (publish_progress.json) is kept next to the zips for reruns within a run.

Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import mimetypes
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from datetime import date, datetime
from pathlib import Path

API_BASE = os.environ.get("ETSY_API_BASE", "https://api.etsy.com").rstrip("/")

AI_LINE = "This game was designed by the shop owner with the help of AI tools."
NON_AFFIL = "Not affiliated with or endorsed by any league, team or player."
# Words that must never appear in a sports listing's title, tags, alt text or file names.
BANNED = [
    "NFL", "NBA", "WNBA", "MLB", "NHL", "MLS", "NCAA", "PGA", "LPGA", "UFC", "FIFA",
    "Super Bowl", "March Madness", "Final Four", "World Series", "Stanley Cup",
    "Sweet Sixteen", "Elite Eight", "Masters", "Pro Bowl", "All-Star", "Heisman",
]
WHO_MADE = {"i_did", "someone_else", "collective"}
WHEN_MADE = {"made_to_order", "2020_2026", "2020_2025", "2010_2019", "2007_2009", "before_2007"}
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_IMAGE_BYTES = 20 * 1024 * 1024
TOKEN_WARN_DAYS = 80          # Etsy refresh tokens last 90 days
PROGRESS_FILE = "publish_progress.json"

WARNINGS: list[str] = []      # surfaced at the top of the report


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def warn(msg: str) -> None:
    if msg not in WARNINGS:
        WARNINGS.append(msg)
        log(f"WARNING: {msg}")


def env(name: str, required: bool = True) -> str | None:
    v = os.environ.get(name, "").strip()
    if required and not v:
        sys.exit(f"environment variable {name} is not set (see the README's cloud environment setup)")
    return v or None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_title(t: str) -> str:
    """Comparison key for titles: Etsy returns HTML entities (&amp; &#39;), so unescape,
    collapse whitespace and ignore case."""
    return " ".join(html.unescape(t or "").split()).casefold()


# --------------------------------------------------------------------------- kit

class Kit:
    """An extracted listing zip."""

    def __init__(self, zip_path: Path, workdir: Path):
        self.zip_path = zip_path
        self.root = workdir
        self.sha = sha256_file(zip_path)
        with zipfile.ZipFile(zip_path) as z:
            for name in z.namelist():
                p = Path(name)
                if p.is_absolute() or ".." in p.parts:
                    raise ValueError(f"unsafe path in zip: {name}")
            z.extractall(workdir)
        self.listing = json.loads((workdir / "listing.json").read_text(encoding="utf-8"))
        self.is_sports = "_sports-" in zip_path.name or zip_path.name.startswith("sports-")

    def path(self, rel: str) -> Path:
        return self.root / rel


def validate(kit: Kit, banned: list[str] = BANNED) -> list[str]:
    """Return a list of problems; empty means the kit may be published."""
    L = kit.listing
    errs: list[str] = []
    for k in ["title", "description", "price", "tags", "quantity", "who_made", "when_made", "images", "files"]:
        if k not in L:
            errs.append(f"listing.json missing '{k}'")
    if errs:
        return errs

    title = L["title"]
    if not isinstance(title, str) or not title.strip():
        errs.append("title is empty")
    elif len(title) > 140:
        errs.append(f"title is {len(title)} chars (max 140)")
    elif not re.fullmatch(r"[A-Za-z0-9 ,&'\-:./()!?]+", title):
        errs.append("title has characters other than letters, numbers, spaces and basic punctuation")

    tags = L["tags"]
    if not isinstance(tags, list) or len(tags) != 13:
        errs.append(f"need exactly 13 tags, got {len(tags) if isinstance(tags, list) else tags!r}")
        tags = tags if isinstance(tags, list) else []
    else:
        if len({t.lower().strip() for t in tags}) != 13:
            errs.append("tags are not unique")
        for t in tags:
            if len(t) > 20:
                errs.append(f"tag over 20 chars: {t!r}")
            if not re.fullmatch(r"[A-Za-z0-9 ]+", t):
                errs.append(f"tag has non letter/number/space characters: {t!r}")

    price = L["price"]
    if isinstance(price, bool) or not isinstance(price, (int, float)) or not (0.20 <= price <= 50):
        errs.append(f"price looks wrong: {price!r}")
    if not isinstance(L["quantity"], int) or not (1 <= L["quantity"] <= 999):
        errs.append(f"quantity looks wrong: {L['quantity']!r}")
    if L["who_made"] not in WHO_MADE:
        errs.append(f"who_made invalid: {L['who_made']!r}")
    if L["when_made"] not in WHEN_MADE:
        errs.append(f"when_made invalid: {L['when_made']!r}")

    desc = L["description"]
    if not isinstance(desc, str) or len(desc) < 200:
        errs.append("description missing or very short")
    else:
        if AI_LINE not in desc:
            errs.append("description lacks the AI disclosure line")
        if "digital download" not in desc.lower():
            errs.append("description doesn't say it is a digital download")
        if re.search(r"</?[a-zA-Z][^>]*>", desc):
            errs.append("description contains HTML")
        if kit.is_sports and NON_AFFIL not in desc:
            errs.append("sports description lacks the non-affiliation line")

    images = L["images"] if isinstance(L["images"], list) else []
    if not (1 <= len(images) <= 10):
        errs.append("need 1 to 10 images")
    for i, im in enumerate(images):
        f = im.get("file", "") if isinstance(im, dict) else ""
        p = kit.path(f)
        if not f or not p.is_file():
            errs.append(f"image {i + 1} missing in zip: {f!r}")
            continue
        if p.stat().st_size > MAX_IMAGE_BYTES:
            errs.append(f"image too large: {f}")
        if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".gif"):
            errs.append(f"image type not allowed: {f}")
        if len(im.get("alt_text", "")) > 250:
            errs.append(f"alt text over 250 chars on {f}")

    files = L["files"] if isinstance(L["files"], list) else []
    if not (1 <= len(files) <= 5):
        errs.append("need 1 to 5 downloadable files")
    for f in files:
        p = kit.path(f)
        if not p.is_file():
            errs.append(f"download file missing in zip: {f!r}")
        elif p.stat().st_size > MAX_FILE_BYTES:
            errs.append(f"download file over 20 MB: {f}")
        elif p.suffix.lower() == ".pdf" and p.read_bytes()[:5] != b"%PDF-":
            errs.append(f"not a valid PDF: {f}")

    if kit.is_sports:
        surfaces = [("title", title)] + [("tag", t) for t in tags]
        surfaces += [("alt text", im.get("alt_text", "")) for im in images if isinstance(im, dict)]
        surfaces += [("file name", Path(f).name) for f in files]
        surfaces += [("image name", Path(im.get("file", "")).name) for im in images if isinstance(im, dict)]
        for word in banned:
            rx = re.compile(r"(?<![A-Za-z])" + re.escape(word) + r"(?![A-Za-z])", re.I)
            for where, text in surfaces:
                if rx.search(text):
                    errs.append(f"trademark term {word!r} in {where}: {text!r}")
    return errs



# --------------------------------------------------------------------------- API

class EtsyError(Exception):
    def __init__(self, status: int, body: str, what: str):
        super().__init__(f"{what}: HTTP {status}: {body[:500]}")
        self.status = status
        self.body = body


class AuthError(RuntimeError):
    """The refresh token was refused. Stops the run; never retried in a loop."""


INVALID_GRANT_MSG = (
    "Etsy token refresh failed with invalid_grant: the refresh token in ETSY_REFRESH_TOKEN expired or "
    "was revoked. Do a fresh Etsy OAuth login, then put the new refresh token in ETSY_REFRESH_TOKEN and "
    "the login date in ETSY_REFRESH_TOKEN_ISSUED. If this happens soon after a successful run, Etsy "
    "probably rotates refresh tokens (each refresh invalidates the one used), and we need a writable "
    "token store after all (see the README).")


def token_age_days() -> int | None:
    issued = env("ETSY_REFRESH_TOKEN_ISSUED", required=False)
    if not issued:
        return None
    try:
        return (date.today() - date.fromisoformat(issued)).days
    except ValueError:
        warn("ETSY_REFRESH_TOKEN_ISSUED is not a YYYY-MM-DD date, so token age can't be checked")
        return None


def check_token_age() -> None:
    age = token_age_days()
    if age is None:
        if not env("ETSY_REFRESH_TOKEN_ISSUED", required=False):
            log("note: ETSY_REFRESH_TOKEN_ISSUED is not set, so there is no early warning before the "
                "refresh token's 90-day expiry")
        return
    if age >= TOKEN_WARN_DAYS:
        warn(f"the Etsy refresh token is {age} days old (Etsy refresh tokens expire after 90 days). "
             "Do a fresh Etsy OAuth login now and update ETSY_REFRESH_TOKEN and ETSY_REFRESH_TOKEN_ISSUED "
             "in the cloud environment, or publishing will stop.")


class Etsy:
    def __init__(self, dry_run: bool = False):
        self.dry_run = dry_run
        self.keystring = env("ETSY_KEYSTRING")
        self.shop_id = env("ETSY_SHOP_ID")
        self.refresh_token = None if dry_run else env("ETSY_REFRESH_TOKEN")
        secret = env("ETSY_SHARED_SECRET", required=False)
        # In the cloud the agent proxy adds x-api-key from the network secret; we send none.
        self.api_key = f"{self.keystring}:{secret}" if secret else None
        self.access_token: str | None = None
        self.expires_at = 0.0
        # A refresh token Etsy returned this run. Memory only: used solely if this same run has to
        # refresh again (an access token lasts an hour), never saved or printed.
        self._returned_refresh: str | None = None
        self.refreshes = 0
        # Scopes Etsy says the access token has (from the refresh response), or None if not reported.
        self.granted_scopes: set[str] | None = None

    # ---- auth
    def refresh(self, refresh_token: str | None = None) -> dict:
        """Exchange a refresh token for an access token (kept in memory). Returns
        {"returned_new_refresh_token": bool}; never returns or prints a token."""
        if self.refreshes == 0:
            check_token_age()
        rt = refresh_token or self._returned_refresh or self.refresh_token
        log("refreshing Etsy access token")
        body = urllib.parse.urlencode({"grant_type": "refresh_token", "client_id": self.keystring,
                                       "refresh_token": rt}).encode()
        headers = {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        req = urllib.request.Request(f"{API_BASE}/v3/public/oauth/token", data=body, method="POST",
                                     headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                tok = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                j = json.loads(raw)
                detail = " ".join(str(j.get(k, "")) for k in ("error", "error_description")).strip()
            except ValueError:
                detail = raw[:200]
            if "invalid_grant" in raw:
                age = token_age_days()
                raise AuthError(INVALID_GRANT_MSG + (f" (ETSY_REFRESH_TOKEN_ISSUED says the token is "
                                                     f"{age} days old.)" if age is not None else ""))
            if e.code == 403 and "api key" in raw.lower():
                raise AuthError("Etsy token refresh failed: the x-api-key network secret for api.etsy.com "
                                "is missing or wrong in the cloud environment")
            raise AuthError(f"Etsy token refresh failed: HTTP {e.code}: {detail}")
        self.refreshes += 1
        self.access_token = tok["access_token"]
        self.expires_at = time.time() + int(tok.get("expires_in", 3600))
        if tok.get("scope"):
            self.granted_scopes = set(str(tok["scope"]).split())
        new = tok.get("refresh_token")
        changed = bool(new) and new != rt
        if changed:
            warn("Etsy returned a different refresh token than the one used; it was ignored (not saved). "
                 "This may mean Etsy rotates refresh tokens. If the next run fails with invalid_grant, "
                 "see the README's \"Test token rotation\".")
            self._returned_refresh = new
        return {"returned_new_refresh_token": changed}

    def _token(self) -> str:
        if not self.access_token or time.time() > self.expires_at - 120:
            self.refresh()
        return self.access_token

    # ---- transport
    def request(self, method: str, path: str, *, form: dict | None = None, json_body=None,
                multipart: tuple[dict, dict] | None = None, query: dict | None = None,
                what: str = "", mutating: bool = True):
        if self.dry_run and mutating:
            log(f"DRY RUN: {method} {path} ({what})")
            return {"listing_id": 0, "state": "draft", "url": "(dry run)", "type": "download"}
        url = f"{API_BASE}/v3/application{path}"
        if query:
            url += "?" + urllib.parse.urlencode(query, doseq=True)
        data, ctype = None, None
        if form is not None:
            data, ctype = urllib.parse.urlencode(form, doseq=True).encode(), "application/x-www-form-urlencoded"
        elif json_body is not None:
            data, ctype = json.dumps(json_body).encode(), "application/json"
        elif multipart is not None:
            data, ctype = encode_multipart(*multipart)

        delay, refreshed = 2.0, False
        for attempt in range(6):
            headers = {"Authorization": f"Bearer {self._token()}", "Accept": "application/json"}
            if self.api_key:
                headers["x-api-key"] = self.api_key
            if ctype:
                headers["Content-Type"] = ctype
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    raw = r.read()
                time.sleep(0.15)  # stay well under Etsy's per-second limit
                return json.loads(raw) if raw else {}
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", "replace")
                if e.code in (401, 403) and "scope" in body.lower():
                    raise AuthError(self._scope_error(what, body))
                if e.code == 401 and not refreshed:
                    refreshed = True
                    self.access_token = None
                    continue
                if e.code == 403 and "api key" in body.lower():
                    raise EtsyError(e.code, body, f"{what} (the x-api-key network secret for api.etsy.com "
                                                  "is missing or wrong in the cloud environment)")
                if e.code == 429 or e.code >= 500:
                    if method == "POST" and e.code >= 500 and attempt >= 1:
                        raise EtsyError(e.code, body, what)  # may have succeeded; a rerun resumes
                    wait = float(e.headers.get("retry-after") or delay)
                    log(f"{what}: HTTP {e.code}, retrying in {wait:.0f}s")
                    time.sleep(wait)
                    delay = min(delay * 2, 60)
                    continue
                raise EtsyError(e.code, body, what)
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt >= 3:
                    raise
                log(f"{what}: network error {e}, retrying")
                time.sleep(delay)
                delay *= 2
        raise EtsyError(0, "too many retries", what)

    # ---- endpoints
    def _scope_error(self, what: str, body: str) -> str:
        """Explain a 401/403 that mentions a scope. Etsy sends "Access token is required for this
        request (requires scope: X)" both when the token lacks X and when no usable token arrived
        at all (missing, stripped by a proxy, or garbage), so compare with the scopes Etsy granted."""
        m = re.search(r"scope:?\s*([a-z_]+)", body)
        need = m.group(1) if m else None
        granted = self.granted_scopes
        relogin = ("Run etsy_login.py on your computer for a fresh login (it asks for listings_r "
                   "listings_w shops_r) and update ETSY_REFRESH_TOKEN and ETSY_REFRESH_TOKEN_ISSUED.")
        if need and granted is not None and need in granted:
            return (f"{what}: Etsy rejected the request saying it needs an access token with scope {need}, "
                    f"but the token refresh reported this token has that scope ({' '.join(sorted(granted))}). "
                    "So the access token is most likely not reaching Etsy: something between this machine "
                    "and api.etsy.com (for example a proxy or a connected Etsy service that sets its own "
                    "Authorization header) is dropping or replacing the 'Authorization: Bearer' header. "
                    "A fresh login will not fix this. Etsy's reply: " + body.strip()[:200])
        if need and granted is not None:
            return (f"{what}: the Etsy token lacks the OAuth scope {need} (it has: "
                    f"{' '.join(sorted(granted)) or 'none'}). " + relogin)
        return (f"{what}: Etsy says this request needs an access token"
                f"{' with scope ' + need if need else ''}. Either the token lacks that scope, or the token "
                "is not reaching Etsy (a proxy or connected service dropping or replacing the "
                "'Authorization' header). Etsy did not report the token's scopes, so the script can't tell "
                "which. If you just logged in with etsy_login.py, suspect the header. Otherwise: " + relogin)

    def me(self):
        return self.request("GET", "/users/me", what="getMe", mutating=False)

    def shop_listings(self, state: str):
        out, offset = [], 0
        while True:
            r = self.request("GET", f"/shops/{self.shop_id}/listings",
                             query={"state": state, "limit": 100, "offset": offset},
                             what=f"list {state} listings", mutating=False)
            out += r.get("results", [])
            offset += 100
            if offset >= r.get("count", 0) or not r.get("results"):
                return out

    def get_listing(self, listing_id: int):
        return self.request("GET", f"/listings/{listing_id}", query={"includes": ["Images"]},
                            what="getListing", mutating=False)

    def get_files(self, listing_id: int):
        return self.request("GET", f"/shops/{self.shop_id}/listings/{listing_id}/files",
                            what="getAllListingFiles", mutating=False)

    def create_draft(self, payload: dict):
        try:
            return self.request("POST", f"/shops/{self.shop_id}/listings", json_body=payload,
                                what="createDraftListing")
        except EtsyError as e:
            if e.status not in (400, 415) or "content" not in e.body.lower():
                raise
        form = {k: (",".join(v) if isinstance(v, list) else v) for k, v in payload.items()}
        form = {k: (str(v).lower() if isinstance(v, bool) else v) for k, v in form.items()}
        return self.request("POST", f"/shops/{self.shop_id}/listings", form=form,
                            what="createDraftListing (form)")

    def update_listing(self, listing_id: int, fields: dict, what: str):
        form = {k: (str(v).lower() if isinstance(v, bool) else v) for k, v in fields.items()}
        return self.request("PATCH", f"/shops/{self.shop_id}/listings/{listing_id}", form=form, what=what)

    def upload_image(self, listing_id: int, path: Path, rank: int, alt: str):
        fields = {"rank": str(rank), "overwrite": "true"}
        if alt:
            fields["alt_text"] = alt
        return self.request("POST", f"/shops/{self.shop_id}/listings/{listing_id}/images",
                            multipart=(fields, {"image": path}), what=f"uploadListingImage {path.name}")

    def upload_file(self, listing_id: int, path: Path, rank: int):
        return self.request("POST", f"/shops/{self.shop_id}/listings/{listing_id}/files",
                            multipart=({"name": path.name, "rank": str(rank)}, {"file": path}),
                            what=f"uploadListingFile {path.name}")

    def taxonomy(self):
        return self.request("GET", "/seller-taxonomy/nodes", what="getSellerTaxonomyNodes", mutating=False)


def encode_multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    boundary = "----nbg" + uuid.uuid4().hex
    parts = []
    for k, v in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, p in files.items():
        ctype = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{p.name}"\r\n'
                      f"Content-Type: {ctype}\r\n\r\n").encode() + p.read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def find_taxonomy(nodes, name: str):
    hits = []

    def walk(ns, trail):
        for n in ns:
            t = trail + [n["name"]]
            if n["name"].lower() == name.lower():
                hits.append((n["id"], " > ".join(t)))
            walk(n.get("children", []), t)

    walk(nodes, [])
    return hits


# --------------------------------------------------------------------------- publish

class ShopIndex:
    """The shop's active and draft listings by normalized title: Etsy is the source of truth."""

    def __init__(self, api: Etsy | None):
        self.active: dict[str, dict] = {}
        self.drafts: dict[str, list[dict]] = {}
        if api is None:  # dry run: no network
            return
        for x in api.shop_listings("active"):
            self.active[norm_title(x.get("title"))] = x
        for x in api.shop_listings("draft"):
            self.drafts.setdefault(norm_title(x.get("title")), []).append(x)
        log(f"shop has {len(self.active)} active and {sum(map(len, self.drafts.values()))} draft listings")

    def draft_for(self, title: str) -> dict | None:
        hits = sorted(self.drafts.get(norm_title(title), []), key=lambda x: x["listing_id"])
        if len(hits) > 1:
            warn(f"{len(hits)} drafts titled {title!r} exist on Etsy (ids "
                 f"{', '.join(str(h['listing_id']) for h in hits)}); resuming the newest. "
                 "Delete the others in Shop Manager.")
        return hits[-1] if hits else None

    def mark_active(self, title: str, listing: dict) -> None:
        self.active[norm_title(title)] = listing
        self.drafts.pop(norm_title(title), None)


class Progress:
    """publish_progress.json next to the zips: which zip became which listing, for reruns within a run.
    Etsy remains the source of truth; this only remembers listing ids."""

    def __init__(self, folder: Path, enabled: bool):
        self.path = folder / PROGRESS_FILE
        self.enabled = enabled
        self.data: dict = {}
        if enabled and self.path.exists():
            try:
                self.data = json.loads(self.path.read_text(encoding="utf-8"))
            except ValueError:
                log(f"ignoring unreadable {self.path.name}")

    def rec(self, kit: Kit) -> dict:
        return self.data.setdefault(kit.sha, {"zip": kit.zip_path.name, "title": kit.listing["title"]})

    def save(self) -> None:
        if not self.enabled:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)


def publish_one(api: Etsy, kit: Kit, shop: ShopIndex, progress: Progress, draft_only: bool) -> dict:
    L = kit.listing
    rec = progress.rec(kit)
    lid = rec.get("listing_id")
    resumed = False

    # 0. where is this listing on Etsy? (progress file first, then the shop's listings by title)
    if lid and not api.dry_run:
        try:
            cur = api.get_listing(lid)
        except EtsyError as e:
            if e.status != 404:
                raise
            cur = None
        if cur and cur.get("state") == "active":
            rec["state"], rec["url"] = "active", cur.get("url") or rec.get("url")
            progress.save()
            return {"result": "skipped", "why": "already published (earlier in this run)", **rec}
        if not cur or cur.get("state") != "draft":
            lid = None
            rec.pop("listing_id", None)
    if not lid:
        live = shop.active.get(norm_title(L["title"]))
        if live:
            return {"result": "skipped", "listing_id": live.get("listing_id"), "url": live.get("url"),
                    "why": "an active listing with this exact title already exists"}
        d = shop.draft_for(L["title"])
        if d:
            lid = d["listing_id"]
            resumed = True
            log(f"  resuming existing draft {lid} found by title")
            if d.get("type") and d.get("type") != "download":
                api.update_listing(lid, {"type": "download"}, "set type=download")
    else:
        resumed = True
        log(f"  resuming draft {lid} from {PROGRESS_FILE}")

    # 1. draft
    if not lid:
        taxonomy_id = env("ETSY_TAXONOMY_ID", required=False)
        if not taxonomy_id:
            raise RuntimeError("set ETSY_TAXONOMY_ID (run: etsy_publish.py taxonomy \"Party Games\")")
        payload = {
            "quantity": L["quantity"], "title": L["title"], "description": L["description"],
            "price": L["price"], "who_made": L["who_made"], "when_made": L["when_made"],
            "taxonomy_id": int(taxonomy_id), "tags": L["tags"], "type": "download",
            "is_supply": bool(L.get("is_supply", False)),
            "should_auto_renew": bool(L.get("should_auto_renew", True)),
        }
        rp = env("ETSY_RETURN_POLICY_ID", required=False)
        if rp:
            payload["return_policy_id"] = int(rp)
        r = api.create_draft(payload)
        lid = r["listing_id"]
        log(f"  draft {lid} created")
        if r.get("type") and r.get("type") != "download":
            api.update_listing(lid, {"type": "download"}, "set type=download")
    rec.update({"listing_id": lid, "state": "draft"})
    rec.setdefault("created", datetime.now().isoformat(timespec="seconds"))
    progress.save()

    # 2. images: upload each rank that Etsy doesn't have yet
    have_ranks: set[int] = set()
    if not api.dry_run:
        imgs = api.get_listing(lid).get("images") or []
        have_ranks = {int(i.get("rank") or 0) for i in imgs}
        if 0 in have_ranks or len(have_ranks) < len(imgs):  # no usable ranks: fall back to the count
            have_ranks = set(range(1, len(imgs) + 1))
    for i, im in enumerate(L["images"]):
        if i + 1 in have_ranks:
            continue
        api.upload_image(lid, kit.path(im["file"]), rank=i + 1, alt=im.get("alt_text", ""))
        log(f"  image {i + 1}/{len(L['images'])} uploaded")

    # 3. digital files: upload each file name that Etsy doesn't have yet
    have = set() if api.dry_run else {f.get("filename") for f in api.get_files(lid).get("results", [])}
    for i, f in enumerate(L["files"]):
        p = kit.path(f)
        if p.name in have:
            continue
        api.upload_file(lid, p, rank=i + 1)
        log(f"  file {p.name} uploaded")

    # 4. verify before going live
    if not api.dry_run:
        n_img = len(api.get_listing(lid).get("images") or [])
        n_files = len(api.get_files(lid).get("results", []))
        if n_img < len(L["images"]) or n_files < len(L["files"]):
            raise RuntimeError(f"Etsy shows {n_img} images / {n_files} files, expected "
                               f"{len(L['images'])} / {len(L['files'])}; left as draft {lid}")

    if resumed:
        rec["resumed"] = True
    if draft_only:
        return {"result": "draft", **rec}

    # 5. publish
    api.update_listing(lid, {"state": "active"}, "publish (state=active)")
    if api.dry_run:
        return {"result": "would-publish", **rec}
    final = api.get_listing(lid)
    if final.get("state") != "active":
        raise RuntimeError(f"listing {lid} state is {final.get('state')!r} after publish")
    rec["state"] = "active"
    rec["url"] = final.get("url") or f"https://www.etsy.com/listing/{lid}"
    rec["published"] = datetime.now().isoformat(timespec="seconds")
    progress.save()
    shop.mark_active(L["title"], final)
    return {"result": "published", **rec}


def cmd_publish(args) -> int:
    api = Etsy(dry_run=args.dry_run)
    zips = sorted({Path(z).resolve() for z in args.zips if Path(z).is_file()})
    if not zips:
        log("no zips found; nothing to do")
        return 0
    progress = Progress(zips[0].parent, enabled=not args.dry_run)

    results: list[dict] = []
    try:
        if not args.dry_run:
            api.refresh()  # the one refresh for this run
        shop = ShopIndex(None if args.dry_run else api)
    except (AuthError, EtsyError) as e:
        log(f"ERROR: {e}")
        write_report(results, args.report, error=str(e))
        return 2

    published, run_titles = 0, set()
    for z in zips:
        log(z.name)
        if published >= args.max:
            results.append({"zip": z.name, "result": "skipped", "why": f"--max {args.max} reached"})
            continue
        with tempfile.TemporaryDirectory() as td:
            try:
                kit = Kit(z, Path(td))
            except Exception as e:
                results.append({"zip": z.name, "result": "rejected", "why": f"unreadable kit: {e}"})
                continue
            errs = validate(kit)
            if errs:
                for e in errs:
                    log(f"  REJECTED: {e}")
                results.append({"zip": z.name, "title": kit.listing.get("title"),
                                "result": "rejected", "why": "; ".join(errs)})
                continue
            key = norm_title(kit.listing["title"])
            if key in run_titles:
                results.append({"zip": z.name, "title": kit.listing["title"], "result": "skipped",
                                "why": "another zip in this batch has the same title"})
                log("  skipped: duplicate title in this batch")
                continue
            run_titles.add(key)
            try:
                r = publish_one(api, kit, shop, progress, args.draft_only)
                r.setdefault("zip", z.name)
                r.setdefault("title", kit.listing["title"])
                results.append(r)
                if r["result"] in ("published", "would-publish"):
                    published += 1
                    log(f"  LIVE{' (resumed draft)' if r.get('resumed') else ''}: {r.get('url')}")
                else:
                    log(f"  {r['result']}: {r.get('why', '')}")
            except AuthError as e:
                log(f"ERROR: {e}")
                results.append({"zip": z.name, "title": kit.listing.get("title"), "result": "failed",
                                "why": str(e)})
                write_report(results, args.report, error=str(e))
                return 2
            except Exception as e:
                log(f"  FAILED: {e}")
                results.append({"zip": z.name, "title": kit.listing.get("title"), "result": "failed",
                                "why": str(e), "listing_id": progress.rec(kit).get("listing_id")})
    write_report(results, args.report)
    return 1 if any(r["result"] in ("failed", "rejected") for r in results) else 0


def write_report(results: list[dict], path: str | None, error: str | None = None) -> None:
    lines = [f"# Etsy publish report - {datetime.now():%Y-%m-%d %H:%M}", ""]
    if error:
        lines += [f"**ERROR:** {error}", ""]
    if WARNINGS:
        lines.append("## Warnings")
        lines += [f"- WARNING: {w}" for w in WARNINGS]
        lines.append("")
    for r in results:
        head = f"- **{r['result'].upper()}** - {r.get('title') or r['zip']}"
        if r.get("resumed") and r["result"] in ("published", "draft", "would-publish"):
            head += " (resumed an existing draft)"
        if r.get("url"):
            head += f" - {r['url']}"
        lines.append(head)
        lines.append(f"  - zip: {r['zip']}" + (f", listing {r['listing_id']}" if r.get("listing_id") else ""))
        if r.get("why"):
            lines.append(f"  - {r['why']}")
    text = "\n".join(lines) + "\n"
    print("\n" + text)
    if path:
        Path(path).write_text(text, encoding="utf-8")


def cmd_check(args) -> int:
    bad = 0
    for z in args.zips:
        with tempfile.TemporaryDirectory() as td:
            try:
                errs = validate(Kit(Path(z), Path(td)))
            except Exception as e:
                errs = [f"unreadable kit: {e}"]
        print(f"{'OK  ' if not errs else 'FAIL'} {Path(z).name}")
        for e in errs:
            print(f"     - {e}")
        bad += bool(errs)
    return 1 if bad else 0


def cmd_taxonomy(args) -> int:
    hits = find_taxonomy(Etsy().taxonomy().get("results", []), args.name)
    for tid, trail in hits:
        print(f"{tid}\t{trail}")
    if not hits:
        print("no exact match; try another name, e.g. \"Games & Puzzles\"")
    return 0


def cmd_whoami(args) -> int:
    me = Etsy().me()
    print(json.dumps({k: me.get(k) for k in ("user_id", "shop_id")}, indent=2))
    return 0


def cmd_token_test(args) -> int:
    """Refresh twice with the same ETSY_REFRESH_TOKEN. No token is printed or saved."""
    api = Etsy()
    first = api.refresh(api.refresh_token)
    log("first refresh OK" + (" (Etsy returned a different refresh token)"
                              if first["returned_new_refresh_token"] else " (same refresh token returned)"))
    if args.wait:
        log(f"waiting {args.wait}s before the second refresh")
        time.sleep(args.wait)
    try:
        api.refresh(api.refresh_token)
    except AuthError as e:
        print("\nRESULT: FAIL. The second refresh with the same token was refused, so Etsy rotates refresh "
              "tokens and the env-var design does not hold. ETSY_REFRESH_TOKEN is now dead: do a fresh OAuth "
              f"login before the next run, and we need a writable token store.\n({e})")
        return 1
    print("\nRESULT: PASS. The second refresh with the same token succeeded, so Etsy does not invalidate a "
          "used refresh token. The env-var design holds (re-login before the 90-day expiry).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish", help="validate, upload and publish zips")
    p.add_argument("zips", nargs="+")
    p.add_argument("--draft-only", action="store_true", help="stop before state=active")
    p.add_argument("--dry-run", action="store_true", help="validate and print calls; change nothing")
    p.add_argument("--max", type=int, default=7, help="max listings to publish this run (default 7)")
    p.add_argument("--report", help="write a markdown report here")
    p.set_defaults(fn=cmd_publish)
    c = sub.add_parser("check", help="validate zips only (no network)")
    c.add_argument("zips", nargs="+")
    c.set_defaults(fn=cmd_check)
    t = sub.add_parser("taxonomy", help="find a seller taxonomy id by exact name")
    t.add_argument("name")
    t.set_defaults(fn=cmd_taxonomy)
    w = sub.add_parser("whoami", help="test credentials")
    w.set_defaults(fn=cmd_whoami)
    tt = sub.add_parser("token-test", help="one-time check: refresh twice with the same refresh token")
    tt.add_argument("--wait", type=int, default=0, help="seconds to wait between the two refreshes")
    tt.set_defaults(fn=cmd_token_test)
    args = ap.parse_args()
    try:
        rc = args.fn(args)
    except (AuthError, EtsyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        rc = 2
    return rc


if __name__ == "__main__":
    sys.exit(main())
