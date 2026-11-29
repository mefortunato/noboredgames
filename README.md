# NoBoredGames

Every Thursday night, Claude Code builds the weekly batch of printable party games. Then `etsy_publish.py` publishes each one **live** on Etsy with no human review.

```
run_weekly.sh
 ├─ claude -p  (weekly_prompt.md)  → outbox/<date>/*.zip, listing_sheet.md, summary.md
 └─ etsy_publish.py publish        → draft → images → files → verify → state=active
                                     → outbox/<date>/publish_report.md
```

Claude never touches the Etsy API or your credentials. Publishing is plain Python, so it does the same thing every week.

## Files

| File | What it is |
|---|---|
| `weekly_prompt.md` | The weekly batch instructions, adapted from the old cloud task for unattended, publish-live runs |
| `etsy_publish.py` | The publisher (standard library only). Subcommands: `publish`, `check`, `taxonomy`, `whoami` |
| `run_weekly.sh` | Runs the build and then the publish, with a lock, logs and a desktop notification |
| `launchd/…plist` | Mac schedule (Thursday 10:43pm). A missed run starts when the Mac wakes |
| `tests/` | A mock Etsy API and a sample-zip maker for testing without touching your shop |

## One-time setup

1. **Credentials.** `mkdir -p ~/.config/noboredgames && cp config.example.json ~/.config/noboredgames/etsy.json && chmod 600 ~/.config/noboredgames/etsy.json`. Fill in the keystring, shared secret, shop_id and refresh_token you already use for drafts. The token needs the `listings_w` and `listings_r` scopes. Etsy rotates refresh tokens on every refresh, and the script saves the new one each time. Don't keep a second copy of the token elsewhere, because using a stale one will fail.
2. **Test the credentials.** Run `python3 etsy_publish.py whoami`.
3. **Category.** Run `python3 etsy_publish.py taxonomy "Party Games"` and put the id it prints into `taxonomy_id` in the config.
4. **Dry run.** Point it at a zip from a past week: `python3 etsy_publish.py publish old.zip --dry-run`. If you want to check one listing end to end, use `--draft-only`, look it over on Etsy, then run it again without the flag to publish it.
5. **Claude Code.** Install Claude Code and sign in with `claude` once. Run `claude -p "say hi" --permission-mode auto` to confirm a headless run works on your plan. If auto mode isn't available, set `CLAUDE_PERMS="--permission-mode acceptEdits --allowedTools Bash,Read,Write,Edit,WebSearch,WebFetch,Glob,Grep"` in the schedule. This gives Claude a full shell in this folder.
6. **Catalog.** If your claude.ai Google Drive/Sheets connectors show up in Claude Code (`/mcp`), the run keeps using the "Etsy Printable Games - Catalog" sheet. Otherwise it uses `catalog.csv` in this repo. To keep your Sales notes, export the sheet to `catalog.csv` once.
7. **Schedule.**
   - Mac: copy the plist to `~/Library/LaunchAgents/`, change the path in it, then run `launchctl load ~/Library/LaunchAgents/com.noboredgames.weekly.plist`.
   - Linux: `crontab -e` and add `43 22 * * 4 /path/to/noboredgames/run_weekly.sh`.

   The computer has to be on, or wake up for the run (`pmset repeat wakeorpoweron R 22:40:00` on a Mac).
8. Once a local run has worked, pause the old cloud "Etsy printable party games (weekly batch)" task so two batches don't get built.

## Safety rails in the publisher

- **Publish gate.** A zip is never uploaded if it fails any of these checks: title ≤140 characters with basic characters only, exactly 13 unique tags of ≤20 characters each, a sane price, the AI-disclosure line, "digital download" wording, no HTML, 1–10 images, 1–5 valid PDFs under 20 MB, and for `sports-` zips the non-affiliation line plus a scan for league and event trademarks in the title, tags, alt text and file names (the list is in `banned_terms` in the config).
- **No duplicates.** It keeps step-by-step state in `~/.config/noboredgames/published.json`. A rerun resumes a half-uploaded listing instead of creating a new one, skips zips that are already live, and won't publish a title that's already active in the shop.
- **Checked before going live.** It confirms the image and file counts on Etsy before switching a listing to active, and confirms the listing is active afterward.
- **Cap per run.** `--max` limits how many listings go live in one run (`MAX_LISTINGS`, default 7). Each listing costs Etsy's $0.20 fee.
- **Modes.** `PUBLISH_MODE=draft` or `PUBLISH_MODE=dry` turns live publishing down for a week without editing anything.

## Rerunning after a failure

Run `./run_weekly.sh` again the same day. If this week's zips already exist, it skips the build and just resumes publishing. To publish a zip from `rejected/` after fixing it, run `python3 etsy_publish.py publish outbox/<date>/rejected/<zip>`.

## Testing

```
python3 tests/mock_etsy.py 8765 &
python3 tests/make_sample_zip.py /tmp/a.zip
ETSY_API_BASE=http://127.0.0.1:8765 ETSY_CONFIG=/tmp/cfg.json python3 etsy_publish.py publish /tmp/a.zip
```

Here `/tmp/cfg.json` is `{"keystring":"testkey","shared_secret":"testsecret","shop_id":42,"refresh_token":"u1.refresh0","taxonomy_id":1}`.
