# NoBoredGames

The weekly Etsy batch runs as a **Claude Code cloud scheduled task** in its own cloud environment. Each Thursday night it builds three printable party-game kits (two party, one sports), checks them, and publishes them **live** on Etsy through `etsy_publish.py`, with no human review.

```
Scheduled task "Etsy printable party games (weekly batch)"  (prompt = weekly_prompt.md)
  environment "NoBoredGames Etsy"  (Trusted network)
   ├─ network secret   x-api-key → api.etsy.com     (the proxy attaches it; never inside the VM)
   ├─ env vars          ETSY_KEYSTRING, ETSY_SHOP_ID, ETSY_TAXONOMY_ID,
   │                    ETSY_REFRESH_TOKEN, ETSY_REFRESH_TOKEN_ISSUED
   ├─ repo              mefortunato/noboredgames     (public: this code)
   └─ connectors        Google Drive / Sheets        (catalog sheet "Etsy Printable Games - Catalog")
  research → build → publish gate → etsy_publish.py publish → listing-sheet doc + catalog + message
```

## How the Etsy credentials work

- **`keystring:shared_secret`** is a **network secret**. The agent proxy adds it as the `x-api-key` header on requests to `api.etsy.com`, so it never enters the session.
- **The refresh token** is the environment variable `ETSY_REFRESH_TOKEN`. Each run refreshes it once and keeps the one-hour access token in memory only. Nothing is written anywhere and no token is ever printed. If Etsy hands back a different refresh token, the script ignores it and logs a one-line warning, since that may mean Etsy rotates tokens (see [Test token rotation](#test-token-rotation)).
- **Token age.** Etsy refresh tokens expire after 90 days. Set `ETSY_REFRESH_TOKEN_ISSUED` to the date of your OAuth login. From day 80 on, each run's report and final message carry a warning telling you to log in again.
- **Etsy is the record of what's published.** Before it creates a draft, the script looks up the shop's active and draft listings with the same title (case-insensitive). An active match is skipped. A draft match is resumed: missing images and files are uploaded, checked, and the listing is published, so there's no duplicate. During a run it also keeps `publish_progress.json` in the output folder for reruns.

## Setup (one time)

1. **Get a refresh token.** On your own computer, run `python3 etsy_login.py` (see [Etsy OAuth login](#etsy-oauth-login)). It prints `ETSY_REFRESH_TOKEN` and `ETSY_REFRESH_TOKEN_ISSUED`.
2. **Create the cloud environment.** At claude.ai/code, open the environment selector and choose **Add environment**. Name it `NoBoredGames Etsy`.
   - **Network access:** Trusted. `api.etsy.com` is reachable through the network secret below.
   - **Environment variables:**
     ```
     ETSY_KEYSTRING=<your app keystring>
     ETSY_SHOP_ID=<numeric shop id>
     ETSY_TAXONOMY_ID=<set after step 4; leave out for now>
     ETSY_REFRESH_TOKEN=<refresh token from step 1, e.g. 12345678.abc...>
     ETSY_REFRESH_TOKEN_ISSUED=<date of the login, YYYY-MM-DD>
     ```
   - Save the environment. Then open it again, select **Network secrets**, then **Add secret**:
     - Secret type: **Bearer**. Name: `Etsy API key`. Allowed websites: `api.etsy.com`.
     - Custom headers: change the name from `Authorization` to `x-api-key`, **clear the `Bearer` prefix**, and paste `<keystring>:<shared_secret>` as the value.
     - On a Team plan without an org-admin role, the shorter form can't set a custom header. In that case, ask an Owner to add the secret.
3. **Run the rotation test once** (next section). Do this before the first scheduled run.
4. **Test it and find the taxonomy id.** Start a cloud session in the `NoBoredGames Etsy` environment with this repo, and ask Claude to run:
   ```
   python3 etsy_publish.py whoami
   python3 etsy_publish.py taxonomy "Party Games"
   ```
   Put the taxonomy id into `ETSY_TAXONOMY_ID`.
5. **Create the scheduled task in Claude Code** (claude.ai/code → Scheduled, not a chat scheduled task): name "Etsy printable party games (weekly batch)", environment `NoBoredGames Etsy`, repository `mefortunato/noboredgames`, weekly on Thursday at 10:43 PM America/New_York, prompt = this repo's `weekly_prompt.md`. Add the Claude Docs, Google Drive and Google Sheets connectors. Without Drive and Sheets, the run skips the catalog step and says so in the report. Then pause any older copy of the task.

## Etsy OAuth login

`etsy_login.py` does Etsy's OAuth 2.0 login with PKCE, using the scopes `listings_r listings_w shops_r`. Run it on your own computer, not in the cloud task. Use it for first setup and whenever the token gets old (the run warns from day 80):

1. At etsy.com/developers/your-apps, open your app and make sure it has a **callback URL** registered. Any URL works, for example `https://localhost:3003/oauth/redirect`, because you only copy the address the browser lands on.
2. Download and run the helper:
   ```
   curl -O https://raw.githubusercontent.com/mefortunato/noboredgames/main/etsy_login.py
   python3 etsy_login.py
   ```
   Enter the keystring, the shared secret (input is hidden) and that callback URL exactly as registered.
3. The helper opens Etsy's consent page. Sign in as the shop owner and click **Allow access**. The browser then goes to the callback URL, and the page may not load. Copy the whole address from the address bar and paste it into the helper within a few minutes, because the code expires quickly.
4. The helper confirms the account (`user_id`, `shop_id`) and prints `ETSY_REFRESH_TOKEN=...` and `ETSY_REFRESH_TOKEN_ISSUED=<today>`. Put both into the `NoBoredGames Etsy` environment variables, replacing the old values. Don't paste them into a chat. Starting a new session picks them up.

## Test token rotation

This design only works if Etsy keeps accepting a refresh token after it's been used. Check this once, in a cloud session in the `NoBoredGames Etsy` environment:

```
python3 etsy_publish.py token-test
```

It refreshes with token A, then refreshes with A again. No token is printed or saved.

- **`RESULT: PASS`** means the second refresh worked, so the env-var design holds. Re-login before day 90, and the age warning will remind you.
- **`RESULT: FAIL`** means Etsy rotates refresh tokens: the first refresh invalidated A. A is now dead, so do a fresh OAuth login before the next run, and see the next section.

Some servers give a short grace period for a used token, so a back-to-back pass is strong but not final. To be thorough, add `--wait 600`, or treat the second weekly run as the real confirmation, since it refreshes with the same A a week later.

## If Etsy turns out to rotate tokens

You'll know because `token-test` fails, or because a run fails with `invalid_grant` soon after a run that worked. The env var can't keep up with a token that changes on every use, so the newest token has to be saved somewhere writable after each refresh: a private repo (encrypted), or a secret store the run can write to. Until that exists, every run would need a fresh login.

## Re-login, if Etsy ever rejects the token

A token error (`invalid_grant`) means the refresh token expired (90 days) or was revoked. Do the Etsy OAuth login again, update `ETSY_REFRESH_TOKEN` and `ETSY_REFRESH_TOKEN_ISSUED` in the environment, and rerun.

## Safety rails in the publisher

- **Publish gate.** A zip is never uploaded if it fails any of these checks: title ≤140 characters with basic characters only, exactly 13 unique tags of ≤20 characters each, a sane price, the AI-disclosure line, "digital download" wording, no HTML, 1–10 images, 1–5 valid PDFs under 20 MB, and for `sports-` zips the non-affiliation line plus a scan for league and event trademarks in the title, tags, alt text and file names.
- **No duplicates.** It skips titles that are already active in the shop, resumes drafts with the same title rather than making new ones, and skips a second zip in the same batch that has the same title.
- **Checked before going live.** It confirms the image and file counts on Etsy before switching a listing to active, and confirms the listing is active afterward.
- **Cap per run.** `--max 3` limits how many listings go live in one run. Each listing costs Etsy's $0.20 fee.
- **Credential rules in the prompt.** Claude calls Etsy only through this script and never prints environment variables.

## Files

| File | What it is |
|---|---|
| `weekly_prompt.md` | The scheduled task's prompt (kept in sync with the task) |
| `etsy_publish.py` | The publisher (standard library only). Subcommands: `publish`, `check`, `whoami`, `taxonomy`, `token-test` |
| `etsy_login.py` | One-time OAuth login (PKCE) that prints a new refresh token and its date. Run it locally |
| `builder/` | Reusable PDF and image build modules. The weekly run creates and improves these |
| `tests/` | A mock Etsy API, a sample-zip maker, and `run_mock_tests.py` |

## Testing without touching your shop

```
python3 tests/run_mock_tests.py
```

That covers the happy path, resuming a half-uploaded draft found by title, skipping an already-active title, the gate rejecting a bad sports zip, the token-age warning, `invalid_grant`, and `token-test`. The mock accepts every refresh token it has issued by default. With `MOCK_ROTATE_STRICT=1`, only the newest one works. By hand:

```
python3 tests/mock_etsy.py 8765 &
python3 tests/make_sample_zip.py /tmp/z/a.zip
ETSY_API_BASE=http://127.0.0.1:8765 ETSY_KEYSTRING=testkey ETSY_SHARED_SECRET=testsecret \
ETSY_SHOP_ID=42 ETSY_TAXONOMY_ID=1 ETSY_REFRESH_TOKEN=u1.refresh0 \
python3 etsy_publish.py publish /tmp/z/*.zip
```
