#!/usr/bin/env python3
"""
etsy_login.py - one-time Etsy OAuth login (PKCE) to get a new refresh token.

Run it on YOUR OWN computer, not in the scheduled task:
    python3 etsy_login.py

It asks for your app keystring, shared secret and callback URL, opens Etsy's consent page,
and after you approve and paste back the URL Etsy redirected you to, it prints the two values
for the "NoBoredGames Etsy" cloud environment:
    ETSY_REFRESH_TOKEN=...
    ETSY_REFRESH_TOKEN_ISSUED=YYYY-MM-DD
Paste those into the environment settings only, never into a chat.

Standard library only (Python 3.9+).
"""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import json
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import date

API_BASE = os.environ.get("ETSY_API_BASE", "https://api.etsy.com").rstrip("/")
CONNECT_URL = os.environ.get("ETSY_CONNECT_URL", "https://www.etsy.com/oauth/connect")
SCOPES = "listings_r listings_w shops_r"


def ask(prompt: str, default: str | None = None, secret: bool = False) -> str:
    if default:
        return default
    v = (getpass.getpass if secret else input)(prompt).strip()
    if not v:
        sys.exit(f"nothing entered for: {prompt.strip()}")
    return v


def post_form(url: str, form: dict, api_key: str) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(), method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded",
                                          "Accept": "application/json", "x-api-key": api_key})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Etsy refused the token exchange: HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}")


def get_me(access_token: str, api_key: str) -> dict:
    req = urllib.request.Request(f"{API_BASE}/v3/application/users/me",
                                 headers={"Authorization": f"Bearer {access_token}", "x-api-key": api_key,
                                          "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keystring", default=os.environ.get("ETSY_KEYSTRING"))
    ap.add_argument("--redirect-uri", help="a callback URL registered on your Etsy app, exactly as registered")
    ap.add_argument("--no-browser", action="store_true", help="print the URL instead of opening a browser")
    args = ap.parse_args()

    keystring = ask("Etsy app keystring: ", args.keystring)
    shared_secret = ask("Etsy app shared secret (hidden): ", os.environ.get("ETSY_SHARED_SECRET"), secret=True)
    redirect_uri = ask("Callback URL registered on the app: ", args.redirect_uri)
    api_key = f"{keystring}:{shared_secret}"

    verifier = secrets.token_urlsafe(64)  # 86 chars, within PKCE's 43-128
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(16)
    url = CONNECT_URL + "?" + urllib.parse.urlencode({
        "response_type": "code", "client_id": keystring, "redirect_uri": redirect_uri, "scope": SCOPES,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256"},
        quote_via=urllib.parse.quote)

    print("\n1. Open this URL, sign in as the NoBoredGames shop owner and click Allow access:\n")
    print("   " + url + "\n")
    if not args.no_browser:
        webbrowser.open(url)
    print("2. Etsy then sends you to your callback URL. The page may not load; that's fine.")
    back = ask("   Paste the FULL address from the browser bar here: ")

    q = urllib.parse.parse_qs(urllib.parse.urlparse(back).query)
    if "error" in q:
        sys.exit(f"Etsy returned an error: {q.get('error')} {q.get('error_description', '')}")
    if q.get("state", [""])[0] != state:
        sys.exit("the state in that URL doesn't match this login; start again")
    code = q.get("code", [""])[0]
    if not code:
        sys.exit("no ?code= in that URL; paste the whole address Etsy redirected you to")

    tok = post_form(f"{API_BASE}/v3/public/oauth/token", {
        "grant_type": "authorization_code", "client_id": keystring, "redirect_uri": redirect_uri,
        "code": code, "code_verifier": verifier}, api_key)
    try:
        me = get_me(tok["access_token"], api_key)
        who = f"user_id {me.get('user_id')}, shop_id {me.get('shop_id')}"
    except Exception as e:  # the token is still good; this is only a check
        who = f"(couldn't confirm the account: {e})"

    print(f"\nLogged in: {who}. Scopes: {tok.get('scope', SCOPES)}")
    print("\n3. Put these two values in the \"NoBoredGames Etsy\" environment's variables "
          "(replace the old ones). Do not paste them into a chat.\n")
    print(f"ETSY_REFRESH_TOKEN={tok['refresh_token']}")
    print(f"ETSY_REFRESH_TOKEN_ISSUED={date.today().isoformat()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
