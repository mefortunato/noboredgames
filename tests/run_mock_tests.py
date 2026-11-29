"""End-to-end tests of etsy_publish.py against tests/mock_etsy.py. Touches no real shop.

Run from the repo root:  python3 tests/run_mock_tests.py
Each scenario starts its own mock server, so scenarios don't share state.
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUB = [sys.executable, str(ROOT / "etsy_publish.py")]
TITLE = "Winter Bingo Printable Family Game Night, Holiday Party Game for Kids and Adults"
FAILS: list[str] = []


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Mock:
    def __init__(self, **env):
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.p = subprocess.Popen([sys.executable, str(ROOT / "tests/mock_etsy.py"), str(self.port)],
                                  env=dict(os.environ, **env))
        for _ in range(50):
            try:
                self.state()
                return
            except OSError:
                time.sleep(0.1)
        raise RuntimeError("mock did not start")

    def state(self):
        with urllib.request.urlopen(self.base + "/_mock/state", timeout=5) as r:
            return json.loads(r.read())

    def seed(self, **d):
        req = urllib.request.Request(self.base + "/_mock/seed", data=json.dumps(d).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())["listing_id"]

    def stop(self):
        self.p.terminate()
        self.p.wait()


def run(mock, *args, token="u1.refresh0", **env):
    e = {k: v for k, v in os.environ.items() if not k.startswith("ETSY_")}
    e.update(ETSY_API_BASE=mock.base, ETSY_KEYSTRING="testkey", ETSY_SHARED_SECRET="testsecret",
             ETSY_SHOP_ID="42", ETSY_TAXONOMY_ID="1", ETSY_REFRESH_TOKEN=token)
    e.update(env)
    r = subprocess.run(PUB + list(args), capture_output=True, text=True, env=e)
    return r.returncode, r.stdout + r.stderr


def make_zip(folder: Path, name: str, *flags) -> Path:
    out = folder / name
    subprocess.run([sys.executable, str(ROOT / "tests/make_sample_zip.py"), str(out), *flags],
                   check=True, capture_output=True)
    return out


def check(name, cond, detail=""):
    print(f"   {'PASS' if cond else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not cond else ""))
    if not cond:
        FAILS.append(name)


def no_token_leak(out):
    return "u1.refresh" not in out and "u1.access" not in out


def scenario(title):
    print(f"\n== {title}")
    return Path(tempfile.mkdtemp(prefix="nbg-test-"))


def main():
    # 1. happy path, plus a second zip with the same title (within-run guard)
    d = scenario("happy path (+ within-run duplicate title, + rotation warning)")
    m = Mock()
    make_zip(d, "2026-12-03_winter-bingo.zip")
    make_zip(d, "2026-12-03_winter-bingo-copy.zip")
    rc, out = run(m, "publish", *map(str, d.glob("*.zip")), "--report", str(d / "r.md"))
    st = m.state()
    rep = (d / "r.md").read_text()
    L = list(st["listings"].values())
    check("exit code 0", rc == 0, f"rc={rc}\n{out}")
    check("exactly one listing created, active", len(L) == 1 and L[0]["state"] == "active", L)
    check("3 images with alt text, 2 files, type=download",
          L and len(L[0]["images"]) == 3 and len(L[0]["files"]) == 2 and L[0]["type"] == "download"
          and all(i["alt_text"] for i in L[0]["images"]))
    check("one token refresh", st["n_refresh"] == 1, st["n_refresh"])
    check("report: PUBLISHED with URL", "**PUBLISHED**" in rep and "etsy.com/listing" in rep, rep)
    check("report: duplicate in batch skipped", "another zip in this batch has the same title" in rep, rep)
    check("report: rotation warning", "different refresh token" in rep, rep)
    check("progress file written in the output folder", (d / "publish_progress.json").exists())
    check("no token printed", no_token_leak(out + rep))
    # rerun with the SAME original token (default non-strict mock): works, publishes nothing new
    rc, out = run(m, "publish", str(d / "2026-12-03_winter-bingo.zip"))
    check("rerun with same token works and skips (non-strict)", rc == 0 and "skipped" in out.lower()
          and len(m.state()["listings"]) == 1, out)
    m.stop()

    # 2. resume a half-uploaded draft found by title (no progress file)
    d = scenario("resume a half-uploaded draft found by title")
    m = Mock()
    lid = m.seed(title=TITLE.upper(), state="draft", images=1, files=["game_letter.pdf"])
    m.seed(title="Some Other Draft", state="draft", images=0)
    make_zip(d, "2026-12-03_winter-bingo.zip")
    rc, out = run(m, "publish", str(d / "2026-12-03_winter-bingo.zip"), "--report", str(d / "r.md"))
    st = m.state()
    L = st["listings"][str(lid)]
    check("exit code 0", rc == 0, out)
    check("no new listing created", len(st["listings"]) == 2, list(st["listings"]))
    check("seeded draft is now active", L["state"] == "active", L["state"])
    check("only missing images uploaded (ranks 2,3)", sorted(i["rank"] for i in L["images"]) == [1, 2, 3],
          L["images"])
    check("only the missing file uploaded", sorted(f["filename"] for f in L["files"])
          == ["game_a4.pdf", "game_letter.pdf"], L["files"])
    check("log says resumed", "resuming existing draft" in out, out)
    check("report says resumed", "resumed an existing draft" in (d / "r.md").read_text())
    m.stop()

    # 3. already-active title (with an HTML-escaped '&' and different case) is skipped
    d = scenario("already-active title is skipped")
    m = Mock()
    t = "Cocoa & Cookies Bingo, Printable Winter Party Game"
    m.seed(title=t.lower(), state="active", images=3, files=["a.pdf"])
    make_zip(d, "2026-12-03_cocoa-bingo.zip", "--title", t)
    rc, out = run(m, "publish", str(d / "2026-12-03_cocoa-bingo.zip"), "--report", str(d / "r.md"))
    st = m.state()
    rep = (d / "r.md").read_text()
    check("exit code 0", rc == 0, out)
    check("no listing created", len(st["listings"]) == 1)
    check("report: SKIPPED, active listing exists",
          "**SKIPPED**" in rep and "active listing with this exact title already exists" in rep, rep)
    m.stop()

    # 4. publish gate rejects a bad sports zip
    d = scenario("gate rejects a bad sports zip")
    m = Mock()
    z = make_zip(d, "2026-12-03_sports-football-trivia-golf.zip", "--sports", "--bad")
    rc, out = run(m, "check", str(z))
    check("check prints FAIL", rc == 1 and "FAIL" in out, out)
    rc, out = run(m, "publish", str(z), "--report", str(d / "r.md"))
    rep = (d / "r.md").read_text()
    check("publish exit code 1", rc == 1, out)
    check("REJECTED for trademark 'NFL' and 12 tags",
          "**REJECTED**" in rep and "'NFL'" in rep and "exactly 13 tags" in rep, rep)
    check("nothing sent to Etsy", len(m.state()["listings"]) == 0)
    print("   " + next(l for l in rep.splitlines() if "trademark" in l).strip()[:150])
    m.stop()

    # 5. token-age warning
    d = scenario("token-age warning (85 days old)")
    m = Mock()
    make_zip(d, "2026-12-03_winter-bingo.zip")
    issued = (date.today() - timedelta(days=85)).isoformat()
    rc, out = run(m, "publish", str(d / "2026-12-03_winter-bingo.zip"), "--report", str(d / "r.md"),
                  ETSY_REFRESH_TOKEN_ISSUED=issued)
    rep = (d / "r.md").read_text()
    check("still publishes", rc == 0 and "**PUBLISHED**" in rep, out)
    check("report has the 85-day warning under Warnings",
          "## Warnings" in rep and "85 days old" in rep and "fresh Etsy OAuth login" in rep, rep)
    print("   " + next(l for l in rep.splitlines() if "days old" in l)[:160] + "...")
    rc, out = run(m, "whoami", ETSY_REFRESH_TOKEN_ISSUED=(date.today() - timedelta(days=10)).isoformat())
    check("no age warning at 10 days", "days old" not in out, out)
    m.stop()

    # 6. invalid_grant
    d = scenario("invalid_grant")
    m = Mock()
    make_zip(d, "2026-12-03_winter-bingo.zip")
    rc, out = run(m, "publish", str(d / "2026-12-03_winter-bingo.zip"), "--report", str(d / "r.md"),
                  token="u1.revoked")
    rep = (d / "r.md").read_text()
    check("exit code 2", rc == 2, f"rc={rc} {out}")
    check("message: expired or revoked + rotation hint",
          "expired or was revoked" in rep and "rotates refresh tokens" in rep
          and "writable token store" in rep, rep)
    check("nothing sent to Etsy", len(m.state()["listings"]) == 0)
    check("no token printed", no_token_leak(out + rep))
    print("   " + next(l for l in rep.splitlines() if "ERROR" in l)[:170] + "...")
    m.stop()

    # 7. token-test against both mock modes
    print("\n== token-test (the one-time rotation check)")
    m = Mock()
    rc, out = run(m, "token-test")
    check("non-strict mock: PASS", rc == 0 and "RESULT: PASS" in out, out)
    check("no token printed", no_token_leak(out))
    m.stop()
    m = Mock(MOCK_ROTATE_STRICT="1")
    rc, out = run(m, "token-test")
    check("strict mock: FAIL with rotation explanation", rc == 1 and "RESULT: FAIL" in out, out)
    m.stop()
    m = Mock(MOCK_ROTATE_STRICT="1")
    make_zip(d, "2026-12-04_x.zip", "--title", "Snowman Charades Cards, Printable Winter Party Game")
    run(m, "whoami")
    rc, out = run(m, "publish", str(d / "2026-12-04_x.zip"))
    check("strict mock: second run with the same env token hits invalid_grant", rc == 2
          and "invalid_grant" in out, out)
    m.stop()

    # 8. token missing an OAuth scope: clear error, no traceback, report written
    d = scenario("token missing an OAuth scope")
    m = Mock(MOCK_NO_SHOPS_R="1")
    make_zip(d, "2026-12-03_winter-bingo.zip")
    rc, out = run(m, "whoami")
    check("whoami: clear scope error, no traceback", rc == 2 and "lacks the OAuth scope shops_r (it has: listings_r listings_w)" in out
          and "Traceback" not in out, out)
    rc, out = run(m, "publish", str(d / "2026-12-03_winter-bingo.zip"), "--report", str(d / "r.md"))
    check("publish: exit 2 with the scope error in the report", rc == 2 and "etsy_login.py" in
          (d / "r.md").read_text() and "Traceback" not in out, out)
    check("only one token refresh (no pointless re-refresh)", m.state()["n_refresh"] == 2, m.state()["n_refresh"])
    m.stop()

    # 9. token has the scope but never reaches Etsy (header dropped): say so, don't blame the login
    scenario("Authorization header dropped on the way to Etsy")
    m = Mock(MOCK_STRIP_AUTH="1")
    rc, out = run(m, "whoami")
    check("whoami: blames the header, not the token's scopes", rc == 2 and "not reaching Etsy" in out
          and "lacks the OAuth scope" not in out and "will not fix" in out and "Traceback" not in out, out)
    m.stop()

    # 10. Etsy doesn't report scopes: say both causes are possible
    scenario("scope error when Etsy reports no scopes")
    m = Mock(MOCK_NO_SHOPS_R="1", MOCK_SCOPE="")
    rc, out = run(m, "whoami")
    check("whoami: names both possible causes", rc == 2 and "can't tell" in out and "etsy_login.py" in out
          and "Traceback" not in out, out)
    m.stop()

    print(f"\n{'ALL PASSED' if not FAILS else f'{len(FAILS)} FAILED: ' + ', '.join(FAILS)}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
