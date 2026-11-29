#!/usr/bin/env python3
"""
etsy_publish.py - publish NoBoredGames listing zips LIVE on Etsy (Open API v3).

For each zip (layout: listing.json, files_to_upload/, listing_images/):
  1. validate the kit (the "publish gate"); a failing zip is never touched on Etsy
  2. createDraftListing (type=download)
  3. upload listing images in order, with alt text
  4. upload the digital files the buyer receives
  5. verify image and file counts on Etsy
  6. updateListing state=active  -> live on etsy.com (Etsy charges the listing fee)
  7. verify the listing is active and record its URL

Every step is recorded in a state file, so a rerun resumes a half-finished zip
instead of creating a duplicate, and an already-published zip is skipped.

Standard library only (Python 3.9+).

Usage:
  python3 etsy_publish.py publish outbox/2026-12-03/*.zip [--draft-only] [--dry-run]
                                  [--max 10] [--report report.md]
  python3 etsy_publish.py check outbox/2026-12-03/*.zip     # validate only, no network
  python3 etsy_publish.py taxonomy "Party Games"            # find a taxonomy_id
  python3 etsy_publish.py whoami                            # test credentials

Config: ~/.config/noboredgames/etsy.json (or $ETSY_CONFIG); see config.example.json.
"""
from __future__ import annotations

import argparse
import hashlib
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
from datetime import datetime
from pathlib import Path

API_BASE = os.environ.get("ETSY_API_BASE", "https://api.etsy.com").rstrip("/")
CONFIG_PATH = Path(os.environ.get("ETSY_CONFIG", "~/.config/noboredgames/etsy.json")).expanduser()
STATE_PATH = Path(os.environ.get("ETSY_STATE", str(CONFIG_PATH.parent / "published.json"))).expanduser()

AI_LINE = "This game was designed by the shop owner with the help of AI tools."
NON_AFFIL = "Not affiliated with or endorsed by any league, team or player."
# Words that must never appear in a sports listing's title, tags, alt text or file names.
DEFAULT_BANNED = [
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


# --------------------------------------------------------------------------- files

def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def save_json_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=path.name, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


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


def validate(kit: Kit, banned: list[str]) -> list[str]:
    """Return a list of problems; empty means the kit may be published."""
    L = kit.listing
    errs: list[str] = []
    required = ["title", "description", "price", "tags", "quantity", "who_made",
                "when_made", "images", "files"]
    for k in required:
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
    else:
        low = [t.lower().strip() for t in tags]
        if len(set(low)) != 13:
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
        if "<" in desc and re.search(r"</?[a-zA-Z][^>]*>", desc):
            errs.append("description contains HTML")
        if kit.is_sports and NON_AFFIL not in desc:
            errs.append("sports description lacks the non-affiliation line")

    images = L["images"]
    if not isinstance(images, list) or not (1 <= len(images) <= 10):
        errs.append("need 1 to 10 images")
        images = []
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
        alt = im.get("alt_text", "")
        if len(alt) > 250:
            errs.append(f"alt text over 250 chars on {f}")

    files = L["files"]
    if not isinstance(files, list) or not (1 <= len(files) <= 5):
        errs.append("need 1 to 5 downloadable files")
        files = []
    for f in files:
        p = kit.path(f)
        if not p.is_file():
            errs.append(f"download file missing in zip: {f!r}")
        elif p.stat().st_size > MAX_FILE_BYTES:
            errs.append(f"download file over 20 MB: {f}")
        elif p.suffix.lower() == ".pdf" and not p.read_bytes()[:5] == b"%PDF-":
            errs.append(f"not a valid PDF: {f}")

    if kit.is_sports:
        surfaces = [("title", title)] + [("tag", t) for t in (tags if isinstance(tags, list) else [])]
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
    def __init__(self, cfg: dict, dry_run: bool = False):
        self.cfg = cfg
        self.dry_run = dry_run
        for k in ("keystring", "shop_id", "refresh_token"):
            if not cfg.get(k):
                sys.exit(f"config {CONFIG_PATH} is missing '{k}'")
        secret = cfg.get("shared_secret")
        self.api_key = f"{cfg['keystring']}:{secret}" if secret else cfg["keystring"]
        self.shop_id = str(cfg["shop_id"])

    # ---- auth
    def _refresh(self) -> None:
        log("refreshing Etsy access token")
        body = urllib.parse.urlencode({
            "grant_type": "refresh_token",
            "client_id": self.cfg["keystring"],
            "refresh_token": self.cfg["refresh_token"],
        }).encode()
        req = urllib.request.Request(f"{API_BASE}/v3/public/oauth/token", data=body, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                tok = json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise EtsyError(e.code, e.read().decode("utf-8", "replace"),
                            "token refresh (if the refresh token expired after 90 days of no use, "
                            "re-run your OAuth login and paste the new refresh_token into the config)")
        self.cfg["access_token"] = tok["access_token"]
        self.cfg["refresh_token"] = tok.get("refresh_token", self.cfg["refresh_token"])
        self.cfg["expires_at"] = int(time.time()) + int(tok.get("expires_in", 3600))
        save_json_atomic(CONFIG_PATH, self.cfg)  # refresh tokens rotate: persist immediately

    def _token(self) -> str:
        if not self.cfg.get("access_token") or time.time() > self.cfg.get("expires_at", 0) - 120:
            self._refresh()
        return self.cfg["access_token"]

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
            headers = {"x-api-key": self.api_key, "Authorization": f"Bearer {self._token()}",
                       "Accept": "application/json"}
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
                    self.cfg["expires_at"] = 0
                    continue
                if e.code == 429 or e.code >= 500:
                    if method == "POST" and e.code >= 500 and attempt >= 1:
                        # a POST that 500s twice may have succeeded; stop and let resume logic check
                        raise EtsyError(e.code, body, what)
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

def publish_one(api: Etsy, kit: Kit, state: dict, cfg: dict, draft_only: bool,
                live_titles: set[str]) -> dict:
    rec = state.setdefault(kit.sha, {"zip": kit.zip_path.name, "title": kit.listing["title"]})
    save = lambda: save_json_atomic(STATE_PATH, state)  # noqa: E731
    L = kit.listing

    if rec.get("state") == "active":
        return {"result": "skipped", "why": "already published", **rec}
    if not rec.get("listing_id") and L["title"].strip().lower() in live_titles:
        return {"result": "skipped", "why": "an active listing with this exact title already exists"}

    # 1. draft
    if not rec.get("listing_id"):
        taxonomy_id = cfg.get("taxonomy_id")
        if not taxonomy_id:
            raise RuntimeError("set taxonomy_id in the config (run: etsy_publish.py taxonomy \"Party Games\")")
        payload = {
            "quantity": L["quantity"], "title": L["title"], "description": L["description"],
            "price": L["price"], "who_made": L["who_made"], "when_made": L["when_made"],
            "taxonomy_id": int(taxonomy_id), "tags": L["tags"], "type": "download",
            "is_supply": bool(L.get("is_supply", False)),
            "should_auto_renew": bool(L.get("should_auto_renew", True)),
        }
        if cfg.get("return_policy_id"):
            payload["return_policy_id"] = int(cfg["return_policy_id"])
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
    final = r if api.dry_run else api.get_listing(lid)
    if final.get("state") != "active" and not api.dry_run:
        raise RuntimeError(f"listing {lid} state is {final.get('state')!r} after publish")
    rec["state"] = "active"
    rec["url"] = final.get("url") or f"https://www.etsy.com/listing/{lid}"
    rec["published"] = datetime.now().isoformat(timespec="seconds")
    if api.dry_run:
        state.pop(kit.sha, None)
        return {"result": "would-publish", **rec}
    save()
    return {"result": "published", **rec}


def cmd_publish(args) -> int:
    cfg = load_json(CONFIG_PATH, None)
    if cfg is None:
        sys.exit(f"no config at {CONFIG_PATH}; copy config.example.json there and fill it in")
    banned = cfg.get("banned_terms", DEFAULT_BANNED)
    api = Etsy(cfg, dry_run=args.dry_run)
    state = load_json(STATE_PATH, {})
    zips = sorted({Path(z).resolve() for z in args.zips if Path(z).is_file()})
    if not zips:
        log("no zips found; nothing to do")
        return 0

    live_titles = set()
    if not args.dry_run:
        live_titles = {x["title"].strip().lower() for x in api.shop_listings("active")}

    results, published = [], 0
    for z in zips:
        log(f"{z.name}")
        if published >= args.max:
            results.append({"zip": z.name, "result": "skipped", "why": f"--max {args.max} reached"})
            continue
        with tempfile.TemporaryDirectory() as td:
            try:
                kit = Kit(z, Path(td))
            except Exception as e:  # bad zip / bad JSON
                results.append({"zip": z.name, "result": "rejected", "why": f"unreadable kit: {e}"})
                continue
            errs = validate(kit, banned)
            if errs:
                for e in errs:
                    log(f"  REJECTED: {e}")
                results.append({"zip": z.name, "title": kit.listing.get("title"),
                                "result": "rejected", "why": "; ".join(errs)})
                continue
            try:
                r = publish_one(api, kit, state, cfg, args.draft_only, live_titles)
                r.setdefault("zip", z.name)
                results.append(r)
                if r["result"] in ("published", "would-publish"):
                    published += 1
                    live_titles.add(kit.listing["title"].strip().lower())
                    log(f"  LIVE: {r.get('url')}")
                else:
                    log(f"  {r['result']}: {r.get('why', '')}")
            except Exception as e:
                log(f"  FAILED: {e}")
                results.append({"zip": z.name, "title": kit.listing.get("title"), "result": "failed",
                                "why": str(e), "listing_id": state.get(kit.sha, {}).get("listing_id")})

    write_report(results, args.report)
    bad = [r for r in results if r["result"] in ("failed", "rejected")]
    return 1 if bad else 0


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
    cfg = load_json(CONFIG_PATH, {}) or {}
    banned = cfg.get("banned_terms", DEFAULT_BANNED)
    bad = 0
    for z in args.zips:
        with tempfile.TemporaryDirectory() as td:
            try:
                errs = validate(Kit(Path(z), Path(td)), banned)
            except Exception as e:
                errs = [f"unreadable kit: {e}"]
        print(f"{'OK  ' if not errs else 'FAIL'} {Path(z).name}")
        for e in errs:
            print(f"     - {e}")
        bad += bool(errs)
    return 1 if bad else 0


def cmd_taxonomy(args) -> int:
    api = Etsy(load_json(CONFIG_PATH, None) or sys.exit(f"no config at {CONFIG_PATH}"))
    hits = find_taxonomy(api.taxonomy().get("results", []), args.name)
    for tid, trail in hits:
        print(f"{tid}\t{trail}")
    if not hits:
        print("no exact match; try another name, e.g. \"Games & Puzzles\"")
    return 0


def cmd_whoami(args) -> int:
    api = Etsy(load_json(CONFIG_PATH, None) or sys.exit(f"no config at {CONFIG_PATH}"))
    print(json.dumps(api.me(), indent=2))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish", help="validate, upload and publish zips")
    p.add_argument("zips", nargs="+")
    p.add_argument("--draft-only", action="store_true", help="stop before state=active")
    p.add_argument("--dry-run", action="store_true", help="validate and print calls; change nothing")
    p.add_argument("--max", type=int, default=10, help="max listings to publish this run (default 10)")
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
