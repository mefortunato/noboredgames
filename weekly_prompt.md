Create this week's batch of THREE original, funny, family-friendly PRINTABLE PARTY GAMES to sell as digital downloads on Etsy (shop name: NoBoredGames), each with a complete ready-to-list kit. The batch has two sections: Section A "Party" (two general party games, Step 2A) and Section B "Sports" (one sports-themed game, Step 2B). Each product is a deep, premium party kit (see DESIGN DEPTH and GAME DEPTH in STEP 3), so put the effort of a bigger batch into these three.

THIS RUN IS UNATTENDED AND ITS OUTPUT GOES LIVE. The user approved automatic publishing: in STEP 6 you run etsy_publish.py, which publishes every zip in OUTPUT_DIR as a LIVE Etsy listing with no human review. So every zip you leave in OUTPUT_DIR must be ready to sell exactly as it is. If a product can't meet every rule below, move its zip to OUTPUT_DIR/rejected/ (never published) and say why in the report. Two excellent products beat three with a flaw. Do not ask questions; make reasonable choices and report them.

SETUP
- Repo: this is a Claude Code cloud session in the "NoBoredGames Etsy" environment, and mefortunato/noboredgames (public; code) is already cloned in the working directory. Below, REPO_DIR is that clone. If it is not there, call add_repo for owner "mefortunato", repo "noboredgames", access "push" and clone it as its result says (--depth 1). Run `git -C REPO_DIR pull --ff-only origin main` first so the run uses the latest etsy_publish.py. Set a commit identity in it if none is set (user.name "NoBoredGames bot", user.email "noboredgames-bot@users.noreply.github.com").
- OUTPUT_DIR = REPO_DIR/outbox/<today's date in America/New_York, YYYY-MM-DD> (outbox/ is git-ignored); create it and OUTPUT_DIR/rejected/. Scratch work goes in OUTPUT_DIR/work/.
- Reusable build modules live in REPO_DIR/builder/. Reuse and improve them rather than starting over each week.

CREDENTIAL RULES (strict)
- Etsy is reached ONLY by running REPO_DIR/etsy_publish.py. Never call api.etsy.com any other way (no curl, no ad-hoc Python).
- Never print, echo, log or cat environment variables, and never copy them into any file, message, doc or commit. Never run `env`, `printenv` or `set` unfiltered.
- Never commit anything to REPO_DIR (public) except files under builder/.

STEP 0 - CATALOG (avoid repeats, learn from sales)
Use the Google Drive / Google Sheets connectors: search Drive for a spreadsheet named exactly "Etsy Printable Games - Catalog" and read every row. If the connectors are unavailable or the sheet can't be found or read, skip this step (and the catalog row in STEP 7), carry on with the batch, and say so in the final report. Columns: Date created | Product title | Game format | Theme / occasion | Target date or season | Suggested price | Zip filename | Listing sheet link | Listed? (user) | Sales (user) | Notes (user) | Section. If the sheet has no "Section" column, add it as a new last header column (do not move or rewrite the user's columns) and treat rows with a blank Section as "Party". Never make a product whose format + theme combination is already in the catalog (for sports trivia golf, a repeat means the same sport + same stat list + same season or all-time list). If the user has filled in Sales or Notes, favor formats and themes that sold and steer away from ones that did not, judging each section separately. Say in the final report whether the catalog was used.

STEP 1 - TREND RESEARCH (use WebSearch; use today's date in America/New_York)
a. Find what is currently trending in Etsy search: look for the latest monthly/weekly Etsy keyword reports (for example eRank's "Top Keywords on Etsy" and similar seller-tool trend pages) and note seasonal and party-related terms.
b. Build an occasion calendar for the next 3 to 10 weeks: holidays, school and sports-season moments (generic only), seasonal events, and observances. Etsy buyers shop ahead, so prioritize occasions 3 to 8 weeks out; an occasion less than 10 days away is too late unless it is huge.
c. Look for broad, family-friendly cultural moments and joke formats that are current (seasonal weather, back-to-school, tax season, daylight saving, etc.).
d. Check what party-game printables already sell on Etsy for those occasions (formats, bundle sizes, price points) so the batch matches proven demand while offering a fresh angle.
e. SPORTS CALENDAR (for Section B): list the major sports moments in the next 1 to 8 weeks across pro and college football, basketball, baseball, hockey, soccer and golf (rivalry weekends, holiday games, bowl and playoff season, the championship game and its watch parties, the college basketball tournament, opening day, golf majors, season starts and drafts). Check which sports party printables sell on Etsy for those moments (trivia, bingo, squares grids, prediction sheets) and at what prices. A big watch-party date can be as little as 7 days out, since buyers print these the day of.

STEP 2A - PICK TWO PARTY PRODUCTS (Section A)
Choose two trend x format matches: at least one seasonal/occasion product for the strongest occasion 3 to 8 weeks out; the other can be a second occasion, a current cultural moment, or an evergreen (birthday, family game night, road trip, baby shower, office party, classroom, etc.). Use two different game formats. Proven formats: bingo (at least 30 unique cards), trivia with answer key, "Most Likely To", "Would You Rather", family survey game (top answers with points), scavenger hunt, charades / act-it-out cards, "Finish the Phrase", emoji-style rebus puzzles drawn with your own simple shapes, "Left Right" pass-the-gift story, mad-lib-style fill-in stories, "Who Knows Grandma/Dad Best", minute-to-win-it challenge cards. At most one product per batch may be a bundle of 3 to 5 games on one theme. Section A products are not sports-themed.

STEP 2B - PICK ONE SPORTS PRODUCT (Section B)
Choose one sports-themed party game tied to the best sports moment from Step 1e: a SPORTS TRIVIA GOLF course (below). To meet GAME DEPTH, build it as a full watch-party kit: the course plus extras such as a bonus "closest to the pin" round, a leaderboard, tie-breaker holes and certificates.

SPORTS TRIVIA GOLF (how the format works):
- A course of 9 or 18 "holes". Each hole names a ranked stat list and a target rank, for example: "Name a player who finished 22nd in rushing yards in the 2025 pro football regular season" or "Name a player ranked 37th on the all-time career three-pointers list". Each player writes down any player they think sits at or near that rank. Strokes for the hole = the distance between the named player's actual rank and the target rank, plus 1, so naming the exact player is a hole in one. A player who is not on the printed list, misspelled beyond recognition, or ineligible is a "lost ball" worth the hole's maximum (for example 11 strokes); state the maximum on every hole. Lowest total wins.
- Give each hole a par that reflects its difficulty (deep ranks and lesser-known stats get a higher par) and print the course par. Ease players in: easier front holes with targets in the top 10 of famous lists, harder back holes. Mix stat categories and eras so one fan can't sweep it.
- Optional "closest to the pin" holes (at most 3 per course): guess a number, such as the 22nd-place rusher's yardage, and score strokes from a printed distance-band table.
- Pages: an instructions page with a worked example of scoring one hole, the course (hole cards or a course sheet), a scorecard for up to 6 players plus a blank one, and an answer key that prints the full ranked list for every hole, covering at least ranks 1 through (target rank + 15) with the stat values shown. Explain ties: tied players share a rank, and any player in a tie counts as that rank.
- Prefer completed-season final lists and all-time career lists, which stay correct and keep selling. Use a season in progress only for a watch-party game whose date is close, and then print "Stats through <date>" on the course and answer key and say so in the description.
- Suggested price: about $4 to $6, or $8 to $12 for a bundle of several courses.

SPORTS FACT ACCURACY
- Take every list from an authoritative stats source (the league's official stats site or a major stats reference site such as the Sports Reference family) and cross-check it against a second reliable source. Save each list as data (CSV or JSON) and build the answer key from that saved data with code, so ranks, stat values and ties are exact and never typed by hand. If a list cannot be fully verified, replace that hole or question.
- Print the stats source and as-of date in small text on the answer key, and list both sources per list in the listing sheet's Sources.

HARD CONTENT RULES
- Family friendly: no profanity, innuendo, alcohol or drug humor, politics, religion-mocking, or jokes at the expense of any group. Suitable for ages 6 to 96.
- Intellectual property filter: NO brand names, trademarks, logos, movie/TV/book/game characters or titles, song lyrics, sports teams or leagues, celebrities or other real people, and no well-known trademarked game names in titles or tags (do not use the names of commercial board games or TV game shows; describe the format generically, e.g. "family survey game"). Generic holidays and seasons are fine. If a trending term is tied to a brand or franchise, skip it.
- Sports exception (Section B only, and only inside the game pages and answer key): real leagues, teams, and professional or college players may be named as plain factual trivia subjects and answers (names and stats, used respectfully, with no jokes about real people). Everywhere else the IP filter above still applies in full: no league, team, player or event trademarks in listing titles, tags, image text, file names, alt text or the description's sales copy (use generic words such as "pro football", "college basketball", "the big game", "championship game watch party", "tournament"); no logos, team uniforms, mascots, or recognizable team color schemes; no photos, likenesses or drawn depictions of real people; no implied endorsement. Listing images may show only generic sports art (balls, fields, flags, scoreboards, a golf-flag motif) and must not show readable player names from the pages. Add this line to the description: "Not affiliated with or endorsed by any league, team or player."
- No gambling: no money, odds, wagers or betting language anywhere; squares grids and prediction sheets are for fun points only.
- Everything is original: write every joke, prompt, question and story yourself. Do not copy text or artwork from existing listings or websites.
- Trivia facts must be verified against a reliable source, and the answer key must be correct.
- Humor quality bar: the jokes should make a tired parent actually laugh. Prefer specific, observational, relatable humor over generic puns. Write more prompts than needed and keep the best.

STEP 3 - BUILD EACH PRODUCT (print-ready)
- Build with Python (reportlab or HTML to PDF, plus Pillow). Reuse and improve the modules in REPO_DIR/builder/ if present; otherwise create them there on the first product. Builder modules contain code only: no product content, no data about the user.
- Deliver each game as PDF in US Letter (8.5 x 11 in) and A4, with 0.5 in safe margins, vector text, and fonts embedded. Lay out every page relative to the page size so both sizes fill the page (no big empty band on A4).
- Fonts: open-licensed (SIL OFL) only. Fetch display, body and handwritten fonts from the npm registry's @fontsource packages (e.g. `npm pack @fontsource/fredoka`, then convert the latin .woff2 files to .ttf with fontTools + brotli). Good pairings: Fredoka or Baloo 2 (playful display), DM Serif Display (vintage/elegant display), Bricolage Grotesque (body), Caveat (handwritten accents). Keep the .ttf files in REPO_DIR/builder/fonts/ with their OFL license text so later runs reuse them. If npm is unreachable, fall back to installed fonts (Inter, Caladea, Liberation) and say so in the report. Check that every glyph you use (arrows, bullets, curly quotes) exists in the font; a missing glyph prints as a box.
- DESIGN DEPTH: each product should look like a premium boutique party kit, not a worksheet. A plain title + grid + body text page is NOT acceptable.
  a. Art direction first: before building, write a short brief per product (in OUTPUT_DIR/work/): concept and mood, a palette of 5 to 7 colors with hex codes (paper tone, ink, 2 main colors, 2 accents, 2 soft tints), a display / body / handwritten font trio, and a signature motif set. Give each product in the batch its own look; do not reuse one look across the batch.
  b. Layered pages: every page has (1) a tinted paper background with a subtle theme pattern (confetti, snowflakes, dots, stripes) at about 8 to 15% opacity, (2) an ornamental frame (double rule, corner ornaments, marquee bulbs, ticket edges or similar), (3) content with clear hierarchy: small letter-spaced eyebrow label, large display title, ribbon or banner subtitle, then body, (4) decorative accents, and (5) a footer. In reportlab, setting a fill color resets transparency, so build colors with an alpha value instead of calling setFillAlpha.
  c. Component vocabulary: use a varied, consistent set: swallowtail ribbons, starburst seals and badges, numbered circles, cards with soft drop shadows, rounded panels, tabs, tickets, point pills, dotted leaders, alternating-tint tables, checkboxes, gauges or meters, timelines, and generous handwritten-font write-in lines.
  d. Illustration: draw an original icon library in code for the theme (aim for 12+ icons; filled shapes with an outline, highlights and small details, not single flat glyphs), and give every bingo square, prompt card or category its own icon. Every product also gets at least one composed hero illustration on its cover, built from layered shapes (for example a big alarm clock with firework bursts and a glow, or a lit game-show board with podiums). No clip art, stock images or emoji fonts.
  e. Variety: no two page types look the same. Card fronts use color coding by category or round. Certificates get a rosette or trophy, a sunburst and a decorative divider.
  f. Ink-saver: always include a black-and-white version, redesigned rather than just converted: white paper, black outlines, pale grey tints, no background pattern, all text still readable.
  g. Legibility still wins: body text at least 8 pt, nothing within the 0.5 in safe margin except the frame, contrast checked on the rendered page. A small "NoBoredGames" credit in the page footer.
- GAME DEPTH: each product is a complete, host-ready party kit of roughly 15 to 40 pages, not just the game sheet:
  a. A cover page (title, hero illustration, "what's inside" strip, 1 to 2 seals such as "30 unique cards").
  b. A host guide page: setup checklist, step-by-step rules with edge cases (ties, disputes, close-enough answers), at least two ways to play or win (for example a quick mode and a long mode, or multiple win patterns drawn as mini diagrams), a suggested timeline for the event, and tips for little kids, big groups and short on time.
  c. The game itself at generous volume: bingo at least 30 unique cards (each pair differing in at least 6 squares, checked with code) plus caller cards; card games at least 40 prompts; trivia or survey games at least 20 rounds, with rising stakes such as round multipliers, plus a bonus or lightning round.
  d. At least three extras from: scoreboard or round tracker, tie-breaker cards, award certificates (several fun categories), team signs or tent cards, a keepsake or fill-in sheet (predictions, memories, letter to future self), strike or buzzer cards, name tags, a "game station" sign.
  e. Everything still fits Etsy's limits: at most 5 PDFs per listing under 20 MB each (typically Letter color, A4 color, Letter ink-saver, A4 ink-saver).
- Include everything needed to play: the pages from GAME DEPTH, answer key where relevant, and for cards a cut-line layout with a scissors mark. Keep each PDF under 20 MB and at most five files per product (Etsy's per-listing limits); merge pages if needed.
- Quality loop: rasterize every page and look at it (make a contact sheet per PDF, then check pages at full size). Fix overflow, clipped text, awkward spacing, typos, duplicate bingo cards, and anything that looks amateur before moving on. Proofread every line. For trivia golf, also re-check with code that every hole's target rank and the answer-key list come from the same saved data.

STEP 4 - BUILD EACH LISTING KIT
- Images: 5 to 7 listing images per product, 2700 x 2025 px JPG (4:3), each under 5 MB. Image 1 is the thumbnail hero: the game pages fanned on a simple original background with a large readable title and a "Printable - Instant Download" badge. Others: what's included, close-ups of the funniest prompts (show enough to sell, not the whole game), how to play in 3 steps, sizes included, and a "digital file, nothing will be shipped" card. Render mockups yourself in Python from the real pages; do not use stock photos or depict people. For Section B, blur or crop away any readable real names and answers in mockups and show the scorecard and instructions instead.
- Title: at most 140 characters, most important search phrase first, natural wording. Use only letters, numbers, spaces and basic punctuation (commas, hyphens, ampersands); no emoji or decorative symbols.
- Tags: exactly 13, each 20 characters or fewer, multi-word phrases, letters/numbers/spaces only, no repeats, no trademarks.
- Description: a strong first two lines, what's included, how to play, sizes, printing tips, "this is a digital download, no physical item is shipped", personal-use license line, and this disclosure on its own clearly visible line near the top: "This game was designed by the shop owner with the help of AI tools." Plain text only (line breaks, no markdown or HTML). Section B descriptions also include the stats as-of date and the non-affiliation line.
- Suggested price: single games about $3 to $5, bundles about $7 to $12, based on what comparable listings charge this week (trivia golf as set in Step 2B). The price you set is the live price.
- Package: one zip per product named YYYY-MM-DD_<short-slug>.zip (Section B slugs start with "sports-", e.g. 2026-11-26_sports-football-trivia-golf.zip) saved directly in OUTPUT_DIR, with this exact layout at the zip root:
    listing.json
    listing.txt            (the same information as readable copy-paste text)
    files_to_upload/       (the PDFs the buyer receives; at most 5)
    listing_images/        (JPGs named 01_hero.jpg, 02_....jpg in upload order)
- listing.json is read by etsy_publish.py, so it must be valid UTF-8 JSON with exactly these keys:
    {
      "title": "<string, max 140 chars>",
      "description": "<string with \n line breaks>",
      "price": 4.50,
      "tags": ["<13 strings, each max 20 chars>"],
      "quantity": 999,
      "who_made": "i_did",
      "when_made": "made_to_order",
      "is_supply": false,
      "should_auto_renew": true,
      "category_hint": "Party Games",
      "images": [{"file": "listing_images/01_hero.jpg", "alt_text": "<plain description of the image, max 250 chars>"}],
      "files": ["files_to_upload/<name>.pdf"]
    }
  Every path in "images" and "files" must exist in the zip, relative to the zip root, with forward slashes.

STEP 5 - PUBLISH GATE (no human will review these, so this replaces the review)
For each zip, before leaving it in OUTPUT_DIR:
a. Run `python3 REPO_DIR/etsy_publish.py check <zip>`; it must print OK. Fix and rebuild on any failure.
b. Re-read the title, tags, description and every alt text one more time as a skeptical Etsy buyer and as an Etsy policy reviewer: typos, claims the product doesn't deliver, anything not family friendly, any brand, character, league, team or player name outside the sports game pages. Fix anything you find.
c. Open the final PDFs (rasterize) and look at every page once more, including the B&W versions.
d. For Section B, re-verify every answer key against the saved data with code.
e. If a product still has any doubt you cannot resolve, move it to OUTPUT_DIR/rejected/.
Finish, gate and save each product before starting the next, Section A first, so a late failure never loses earlier ones.

STEP 6 - PUBLISH
Run once, from the working directory (the environment already provides every variable it needs; add none):
    python3 <REPO_DIR>/etsy_publish.py publish <OUTPUT_DIR>/*.zip --max 3 --report <OUTPUT_DIR>/publish_report.md
- It refreshes the Etsy token once, then for each zip looks up the shop's active and draft listings by exact title: an active match is skipped, a draft match is resumed (missing images and files uploaded, verified, published), and otherwise it creates the draft, uploads images and files, verifies them and publishes. It keeps OUTPUT_DIR/publish_progress.json for reruns; leave that file alone.
- If the report has a "Warnings" section (for example an old Etsy token or a changed refresh token), copy every warning word for word into the final message in STEP 7.
- If it fails with a token error (invalid_grant), an x-api-key error, or a missing environment variable, do not retry in a loop and do not try to work around it: report the exact error line in STEP 7 so the user can fix the environment. The zips stay ready for a rerun.
- If a zip is REJECTED by the gate, fix the kit and rebuild it if you can do so within the rules, then rerun the same command (it resumes and skips finished zips). Otherwise move it to rejected/.
- If a zip FAILED partway, rerun the same command once; it resumes from the step that failed.
- Do not run it with --dry-run or --draft-only.

STEP 7 - RECORDS AND REPORT
- If you improved REPO_DIR/builder/, commit only that folder ("Update builder modules") and push to main (git -c push.negotiate=true push origin HEAD:main; pull --rebase and retry once if rejected).
- Archive the batch: send all zips (including rejected ones) with SendUserFile in one call, with a caption listing each product, its section and whether it went live.
- Create one listing sheet titled "Etsy Party Games - Week of <today's date>": a Claude Doc if Claude Docs tools are available in this session; otherwise a Google Doc made with the Google Docs / Google Drive connectors; if neither works, write it as OUTPUT_DIR/listing_sheet.md and send it with SendUserFile. Say in the final report which one you used. Contents: at the top, the publish results (each product: LIVE with its Etsy URL, REJECTED or FAILED with the reason). Then a "Party" heading with one section per Section A product and a "Sports" heading with one section per Section B product, each with: title, target occasion and why it was chosen (trend evidence in one or two lines), zip filename, price, the 13 tags as a comma-separated line, the full description, and a short "Sources:" list of the pages used for trend research and fact checks (for sports products, both stats sources per list and the as-of date).
- If the catalog sheet was available in STEP 0, append one row per product to it, with Section set to "Party" or "Sports", "Listing sheet link" set to the doc, and "Listed? (user)" set to the Etsy URL for live listings or "not listed: <reason>".
- End the run with a final report as your last message (it becomes the scheduled task's completion summary): the products grouped by section with target occasion, price and live Etsy link; the trends and sports moments they are based on; the listing sheet link; anything rejected, failed or skipped and why (with the exact error line for any credential or environment problem); every warning from the publish report, word for word; whether the catalog was used (and if not, why); and one suggestion for next week based on the catalog's sales notes if there are any.
