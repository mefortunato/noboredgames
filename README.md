# NoBoredGames

The weekly Etsy batch runs as a **Claude Code cloud scheduled task** in its own cloud environment. Each Thursday night it builds seven printable party games, checks them, and publishes them **live** on Etsy through `etsy_publish.py`, with no human review.

```
Scheduled task "Etsy printable party games (weekly batch)"  (prompt = weekly_prompt.md)
  environment "NoBoredGames Etsy"
   ├─ network secret   x-api-key → api.etsy.com        (the proxy attaches it; never inside the VM)
   ├─ env vars          ETSY_KEYSTRING, ETSY_SHOP_ID, ETSY_TAXONOMY_ID, ETSY_STATE_KEY, (bootstrap token)
   └─ repos             mefortunato/noboredgames        (public: this code)
                        mefortunato/noboredgames-state  (PRIVATE: etsy_tokens.enc, published.json, catalog.csv)
  research → build → publish gate → etsy_publish.py publish → listing-sheet doc + catalog + message
```

## Why the refresh token lives in a private repo

Etsy access tokens last one hour. The refresh token is what keeps the integration alive, and Etsy issues a new one each time it's used. A network secret is a fixed value, so it can't keep up with a token that changes every run, and each cloud run starts from a fresh VM with nothing left on disk. So after every refresh, `etsy_publish.py` encrypts the new refresh token (openssl AES-256, PBKDF2, with `ETSY_STATE_KEY` as the passphrase) and pushes it to the private state repo before it touches any listing. Plaintext exists only in memory. If that push fails, the run stops rather than risk losing the only copy.

The static part of your Etsy credential, `keystring:shared_secret`, is a **network secret**, so it never enters the session at all.

## Setup (one time)

1. **Create a private repo** named `mefortunato/noboredgames-state`, initialized with a README so it has a `main` branch. Make sure the Claude GitHub app can access it, the same way it reaches your other repos.
2. **Make a passphrase** for `ETSY_STATE_KEY`: a long random string, for example from your password manager or `openssl rand -base64 32`. Keep a copy in your password manager. Without it, the encrypted token can't be read, and you'd need a fresh Etsy login.
3. **Create the cloud environment.** At claude.ai/code, open the environment selector and choose **Add environment**. Name it `NoBoredGames Etsy`.
   - **Network access:** Trusted. `api.etsy.com` is reachable through the network secret below.
   - **Environment variables:**
     ```
     ETSY_KEYSTRING=<your app keystring>
     ETSY_SHOP_ID=<numeric shop id>
     ETSY_TAXONOMY_ID=<set after step 5; leave out for now>
     ETSY_STATE_KEY=<passphrase from step 2>
     ETSY_BOOTSTRAP_REFRESH_TOKEN=<your current refresh token, e.g. 12345678.abc...>
     ```
   - Save the environment. Then open it again, select **Network secrets**, then **Add secret**:
     - Secret type: **Bearer**. Name: `Etsy API key`. Allowed websites: `api.etsy.com`.
     - Custom headers: change the name from `Authorization` to `x-api-key`, **clear the `Bearer` prefix**, and paste `<keystring>:<shared_secret>` as the value.
     - On a Team plan without an org-admin role, the shorter form can't set a custom header. In that case, ask an Owner to add the secret.
4. **Stop using the old token elsewhere.** Once the cloud owns the refresh token, don't run your local `etsy_drafts.py` with the same token. Each refresh issues a new token, and two copies refreshing on their own will lock one of them out. If you need both, do a separate OAuth login for each.
5. **Test it and find the taxonomy id.** Start a cloud session in the `NoBoredGames Etsy` environment, attach both repos, and ask Claude to run:
   ```
   ETSY_STATE_DIR=<state clone> python3 <code clone>/etsy_publish.py whoami
   ETSY_STATE_DIR=<state clone> python3 <code clone>/etsy_publish.py taxonomy "Party Games"
   ```
   `whoami` also seals your bootstrap token into the state repo, so you should see a "Rotate Etsy token" commit there. Put the taxonomy id into `ETSY_TAXONOMY_ID`, then **delete `ETSY_BOOTSTRAP_REFRESH_TOKEN`** from the environment.
6. **Point the scheduled task at the environment.** Open the "Etsy printable party games (weekly batch)" task's settings and choose `NoBoredGames Etsy` as its environment. Its prompt is already this repo's `weekly_prompt.md`.

## Re-login, if Etsy ever rejects the token

A token error (`invalid_grant`) means the refresh token expired after 90 days without a run, or was revoked. Do the Etsy OAuth login again and put the new refresh token in `ETSY_BOOTSTRAP_REFRESH_TOKEN`. The next run notices that it's new, uses it, and re-seals it. Then delete the variable.

## Safety rails in the publisher

- **Publish gate.** A zip is never uploaded if it fails any of these checks: title ≤140 characters with basic characters only, exactly 13 unique tags of ≤20 characters each, a sane price, the AI-disclosure line, "digital download" wording, no HTML, 1–10 images, 1–5 valid PDFs under 20 MB, and for `sports-` zips the non-affiliation line plus a scan for league and event trademarks in the title, tags, alt text and file names.
- **No duplicates.** Step-by-step state goes into `published.json` in the state repo and is pushed after every zip. A rerun resumes a half-uploaded listing, skips zips that are already live, and won't publish a title that's already active in the shop.
- **Checked before going live.** It confirms the image and file counts on Etsy before switching a listing to active, and confirms the listing is active afterward.
- **Cap per run.** `--max 7` limits how many listings go live in one run. Each listing costs Etsy's $0.20 fee.
- **Credential rules in the prompt.** Claude calls Etsy only through this script and never prints environment variables or the token file.

## Files

| File | What it is |
|---|---|
| `weekly_prompt.md` | The scheduled task's prompt (kept in sync with the task) |
| `etsy_publish.py` | The publisher (standard library only, plus `openssl` and `git`). Subcommands: `publish`, `check`, `whoami`, `taxonomy` |
| `builder/` | Reusable PDF and image build modules. The weekly run creates and improves these |
| `tests/` | A mock Etsy API (it revokes old refresh tokens, like a strict server) and a sample-zip maker |

## Testing without touching your shop

```
python3 tests/mock_etsy.py 8765 &
python3 tests/make_sample_zip.py /tmp/z/a.zip
git init -q --bare /tmp/state.git && git clone -q /tmp/state.git /tmp/state \
  && git -C /tmp/state commit -q --allow-empty -m init && git -C /tmp/state push -q origin HEAD
ETSY_API_BASE=http://127.0.0.1:8765 ETSY_STATE_DIR=/tmp/state ETSY_STATE_KEY=test \
ETSY_KEYSTRING=testkey ETSY_SHARED_SECRET=testsecret ETSY_SHOP_ID=42 ETSY_TAXONOMY_ID=1 \
ETSY_BOOTSTRAP_REFRESH_TOKEN=u1.refresh0 python3 etsy_publish.py publish /tmp/z/*.zip
```
