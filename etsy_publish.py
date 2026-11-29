#!/usr/bin/env python3
"""
etsy_publish.py - publish NoBoredGames listing zips LIVE on Etsy (Open API v3).

Built to run inside a Claude Code cloud scheduled task:
  * x-api-key (keystring:shared_secret) is a cloud-environment NETWORK SECRET that the
    agent proxy attaches to requests for api.etsy.com, so it never enters the session.
  * Etsy rotates the refresh token on every refresh, so the current one is kept
    ENCRYPTED (openssl AES-256, passphrase in $ETSY_STATE_KEY) in a PRIVATE state repo,
    committed and pushed right after each refresh. It is decrypted only in memory.
  * published.json (which zip became which listing, step by step) lives in the same repo,
    so reruns resume half-finished listings and never publish a zip twice.

For each zip (layout: listing.json, files_to_upload/, listing_images/):
  validate (the publish gate) -> createDraftListing (type=download) -> upload images with
  alt text -> upload digital files -> verify counts -> state=active -> verify active.

Environment (cloud environment variables):
  ETSY_STATE_DIR           path of the private state repo clone          (required)
  ETSY_STATE_KEY           passphrase for etsy_tokens.enc                 (required)
  ETSY_KEYSTRING           your app keystring (the public client_id)      (required)
  ETSY_SHOP_ID             numeric shop id                                (required)
  ETSY_TAXONOMY_ID         seller taxonomy id for the listings            (required to publish)
  ETSY_RETURN_POLICY_ID    optional
  ETSY_BOOTSTRAP_REFRESH_TOKEN  a refresh token from a fresh OAuth login. Used when it differs
                           from the last one seen, i.e. on first setup and after a re-login.
                           Remove it from the environment after the first successful run.
  ETSY_SHARED_SECRET       only for testing outside the cloud; normally the proxy adds x-api-key
  ETSY_API_BASE            only for tests (mock server)

Usage:
  python3 etsy_publish.py publish OUTDIR/*.zip [--draft-only] [--dry-run] [--max 7] [--report r.md]
  python3 etsy_publish.py check OUTDIR/*.zip       # validate only, no network
  python3 etsy_publish.py whoami                   # test credentials (also refreshes + saves token)
  python3 etsy_publish.py taxonomy "Party Games"   # find a taxonomy id

Standard library only (Python 3.9+), plus the openssl and git command-line tools.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from datetime import datetime, timezone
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


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def env(name: str, required: bool = True) -> str | None:
    v = os.environ.get(name, "").strip()
    if required and not v:
        sys.exit(f"environment variable {name} is not set (see the README's cloud environment setup)")
    return v or None


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# --------------------------------------------------------------------------- state repo

class TokenPersistError(RuntimeError):
    pass


class StateRepo:
    """Encrypted token + publish state in a private git repo clone."""

    TOKENS = "etsy_tokens.enc"
    STATE = "published.json"

    def __init__(self, path: str, passphrase: str):
        self.dir = Path(path)
        if not (self.dir / ".git").exists():
            sys.exit(f"ETSY_STATE_DIR={path} is not a git clone of the private state repo")
        self.passphrase = passphrase

    # ---- crypto (openssl so the format is portable and auditable)
    def _openssl(self, args: list[str], data: bytes) -> bytes:
        e = dict(os.environ, NBG_PASS=self.passphrase)
        r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-md", "sha256",
                            *args, "-pass", "env:NBG_PASS"], input=data, capture_output=True, env=e)
        if r.returncode != 0:
            raise RuntimeError("openssl failed (wrong ETSY_STATE_KEY or corrupt etsy_tokens.enc)")
        return r.stdout

    def read_tokens(self) -> dict:
        p = self.dir / self.TOKENS
        if not p.exists():
            return {}
        return json.loads(self._openssl(["-d"], p.read_bytes()))

    def write_tokens(self, tokens: dict) -> None:
        blob = self._openssl(["-salt"], json.dumps(tokens).encode())
        tmp = self.dir / (self.TOKENS + ".tmp")
        tmp.write_bytes(blob)
        os.replace(tmp, self.dir / self.TOKENS)
        self.commit_and_push([self.TOKENS], "Rotate Etsy token", must_push=True)

    # ---- publish state (not secret)
    def read_state(self) -> dict:
        p = self.dir / self.STATE
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def write_state(self, state: dict) -> None:
        tmp = self.dir / (self.STATE + ".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.dir / self.STATE)

    # ---- git
    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", str(self.dir), *args], capture_output=True, text=True, check=check)

    def commit_and_push(self, files: list[str], msg: str, must_push: bool = False) -> bool:
        self._git("add", *files)
        if self._git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return True  # nothing changed
        self._git("commit", "-q", "-m", msg)
        for attempt in range(4):
            r = self._git("-c", "push.negotiate=true", "push", "-q", "origin", "HEAD", check=False)
            if r.returncode == 0:
                return True
            log(f"state repo push failed (attempt {attempt + 1}): {r.stderr.strip()[:200]}")
            self._git("pull", "-q", "--rebase", "origin", self._branch(), check=False)
            time.sleep(3 * (attempt + 1))
        if must_push:
            raise TokenPersistError(
                "the rotated Etsy refresh token could not be pushed to the state repo. It is committed in "
                f"{self.dir} in this session only. Stop now: push that repo by hand from this session "
                "(git -C <state dir> push) before it ends, or Etsy will need a fresh OAuth login.")
        return False

    def _branch(self) -> str:
        return self._git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() or "main"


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


class Etsy:
    def __init__(self, repo: StateRepo, dry_run: bool = False):
        self.repo = repo
        self.dry_run = dry_run
        self.keystring = env("ETSY_KEYSTRING")
        self.shop_id = env("ETSY_SHOP_ID")
        secret = env("ETSY_SHARED_SECRET", required=False)
        # In the cloud the agent proxy adds x-api-key from the network secret; we send none.
        self.api_key = f"{self.keystring}:{secret}" if secret else None
        self.access_token: str | None = None
        self.expires_at = 0.0

    # ---- auth
    def _pick_refresh_token(self) -> tuple[str, dict]:
        tokens = self.repo.read_tokens()
        boot = env("ETSY_BOOTSTRAP_REFRESH_TOKEN", required=False)
        if boot and sha256_bytes(boot.encode()) != tokens.get("bootstrap_sha"):
            log("using ETSY_BOOTSTRAP_REFRESH_TOKEN (new OAuth login)")
            return boot, {"bootstrap_sha": sha256_bytes(boot.encode())}
        if not tokens.get("refresh_token"):
            sys.exit("no Etsy token yet: set ETSY_BOOTSTRAP_REFRESH_TOKEN in the cloud environment "
                     "for the first run (see README)")
        return tokens["refresh_token"], {"bootstrap_sha": tokens.get("bootstrap_sha")}

    def refresh(self) -> None:
        refresh_token, meta = self._pick_refresh_token()
        log("refreshing Etsy access token")
        body = urllib.parse.urlencode({"grant_type": "refresh_token", "client_id": self.keystring,
                                       "refresh_token": refresh_token}).encode()
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        req = urllib.request.Request(f"{API_BASE}/v3/public/oauth/token", data=body, method="POST",
                                     headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                tok = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise EtsyError(e.code, e.read().decode("utf-8", "replace"),
                            "token refresh failed. If this says invalid_grant, the refresh token expired or "
                            "was revoked: log in to Etsy OAuth again and put the new refresh token in "
                            "ETSY_BOOTSTRAP_REFRESH_TOKEN")
        self.access_token = tok["access_token"]
        self.expires_at = time.time() + int(tok.get("expires_in", 3600))
        new_refresh = tok.get("refresh_token") or refresh_token
        # Persist BEFORE doing anything else: if Etsy revoked the old one, this is the only copy.
        self.repo.write_tokens({"refresh_token": new_refresh, "bootstrap_sha": meta["bootstrap_sha"],
                                "updated": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        log("rotated refresh token saved to the state repo")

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
                if e.code == 401 and not refreshed:
                    refreshed = True
                    self.access_token = None
                    continue
                if e.code == 403 and "api key" in body.lower():
                    raise EtsyError(e.code, body, f"{what} (the x-api-key network secret for api.etsy.com "
                                                  "is missing or wrong in the cloud environment)")
                if e.code == 429 or e.code >= 500:
                    if method == "POST" and e.code >= 500 and attempt >= 1:
                        raise EtsyError(e.code, body, what)  # may have succeeded; resume logic will check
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

def publish_one(api: Etsy, kit: Kit, state: dict, save, draft_only: bool, live_titles: set[str]) -> dict:
    rec = state.setdefault(kit.sha, {"zip": kit.zip_path.name, "title": kit.listing["title"]})
    L = kit.listing

    if rec.get("state") == "active":
        return {"result": "skipped", "why": "already published", **rec}
    if not rec.get("listing_id") and L["title"].strip().lower() in live_titles:
        return {"result": "skipped", "why": "an active listing with this exact title already exists"}

    # 1. draft
    if not rec.get("listing_id"):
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
        rec["listing_id"] = r["listing_id"]
        rec["state"] = "draft"
        rec["created"] = datetime.now().isoformat(timespec="seconds")
        save()
        log(f"  draft {rec['listing_id']} created")
        if r.get("type") and r.get("type") != "download":
            api.update_listing(rec["listing_id"], {"type": "download"}, "set type=download")
    lid = rec["listing_id"]

    # 2. images (resume from the count already on Etsy)
    on_etsy = 0 if api.dry_run else len(api.get_listing(lid).get("images") or [])
    for i, im in enumerate(L["images"]):
        if i < on_etsy:
            continue
        api.upload_image(lid, kit.path(im["file"]), rank=i + 1, alt=im.get("alt_text", ""))
        log(f"  image {i + 1}/{len(L['images'])} uploaded")
    rec["images"] = len(L["images"])
    save()

    # 3. digital files
    have = set() if api.dry_run else {f.get("filename") for f in api.get_files(lid).get("results", [])}
    for i, f in enumerate(L["files"]):
        p = kit.path(f)
        if p.name in have:
            continue
        api.upload_file(lid, p, rank=i + 1)
        log(f"  file {p.name} uploaded")
    rec["files"] = len(L["files"])
    save()

    # 4. verify before going live
    if not api.dry_run:
        n_img = len(api.get_listing(lid).get("images") or [])
        n_files = len(api.get_files(lid).get("results", []))
        if n_img < len(L["images"]) or n_files < len(L["files"]):
            raise RuntimeError(f"Etsy shows {n_img} images / {n_files} files, expected "
                               f"{len(L['images'])} / {len(L['files'])}; left as draft")

    if draft_only:
        return {"result": "draft", **rec}

    # 5. publish
    r = api.update_listing(lid, {"state": "active"}, "publish (state=active)")
    if api.dry_run:
        state.pop(kit.sha, None)
        return {"result": "would-publish", **rec}
    final = api.get_listing(lid)
    if final.get("state") != "active":
        raise RuntimeError(f"listing {lid} state is {final.get('state')!r} after publish")
    rec["state"] = "active"
    rec["url"] = final.get("url") or f"https://www.etsy.com/listing/{lid}"
    rec["published"] = datetime.now().isoformat(timespec="seconds")
    save()
    return {"result": "published", **rec}


def open_repo() -> StateRepo:
    return StateRepo(env("ETSY_STATE_DIR"), env("ETSY_STATE_KEY"))


def cmd_publish(args) -> int:
    repo = open_repo()
    api = Etsy(repo, dry_run=args.dry_run)
    zips = sorted({Path(z).resolve() for z in args.zips if Path(z).is_file()})
    if not zips:
        log("no zips found; nothing to do")
        return 0
    state = repo.read_state()
    save = lambda: repo.write_state(state)  # noqa: E731

    live_titles: set[str] = set()
    if not args.dry_run:
        api.refresh()  # rotate + persist the token first, before touching any listing
        live_titles = {x["title"].strip().lower() for x in api.shop_listings("active")}

    results, published = [], 0
    try:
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
                try:
                    r = publish_one(api, kit, state, save, args.draft_only, live_titles)
                    r.setdefault("zip", z.name)
                    results.append(r)
                    if r["result"] in ("published", "would-publish"):
                        published += 1
                        live_titles.add(kit.listing["title"].strip().lower())
                        log(f"  LIVE: {r.get('url')}")
                    else:
                        log(f"  {r['result']}: {r.get('why', '')}")
                except TokenPersistError:
                    raise
                except Exception as e:
                    log(f"  FAILED: {e}")
                    results.append({"zip": z.name, "title": kit.listing.get("title"), "result": "failed",
                                    "why": str(e), "listing_id": state.get(kit.sha, {}).get("listing_id")})
            if not args.dry_run:
                repo.commit_and_push([StateRepo.STATE], f"Publish state: {z.name}")
    finally:
        if not args.dry_run:
            repo.commit_and_push([StateRepo.STATE], "Publish state")
        write_report(results, args.report)
    return 1 if any(r["result"] in ("failed", "rejected") for r in results) else 0


def write_report(results: list[dict], path: str | None) -> None:
    lines = [f"# Etsy publish report - {datetime.now():%Y-%m-%d %H:%M}", ""]
    for r in results:
        head = f"- **{r['result'].upper()}** - {r.get('title') or r['zip']}"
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
    hits = find_taxonomy(Etsy(open_repo()).taxonomy().get("results", []), args.name)
    for tid, trail in hits:
        print(f"{tid}\t{trail}")
    if not hits:
        print("no exact match; try another name, e.g. \"Games & Puzzles\"")
    return 0


def cmd_whoami(args) -> int:
    me = Etsy(open_repo()).me()
    print(json.dumps({k: me.get(k) for k in ("user_id", "shop_id")}, indent=2))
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
    args = ap.parse_args()
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
