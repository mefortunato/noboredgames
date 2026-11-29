Create this week's batch of SEVEN original, funny, family-friendly PRINTABLE PARTY GAMES to sell as digital downloads on Etsy (shop name: NoBoredGames), each with a complete ready-to-list kit. The batch has two sections: Section A "Party" (five general party games, Step 2A) and Section B "Sports" (two sports-themed games, Step 2B).

THIS RUN IS UNATTENDED AND ITS OUTPUT GOES LIVE. You are running headless on the user's computer from run_weekly.sh. When you finish, that script runs etsy_publish.py, which publishes every zip left in OUTPUT_DIR as a LIVE Etsy listing with no human review. So:
- Every zip you leave in OUTPUT_DIR must be ready to sell exactly as it is. If a product can't meet every rule below, move its zip to OUTPUT_DIR/rejected/ (which is never published) and say why in the summary. Five excellent products beat seven with a flaw.
- Do not call the Etsy API yourself, do not read ~/.config/noboredgames/, and do not run etsy_publish.py publish. You may run `python3 etsy_publish.py check <zip>` (validation only, no network) as part of your checks.
- Do not ask questions; make reasonable choices and note them in the summary.
- Work only inside OUTPUT_DIR (scratch work in OUTPUT_DIR/work/) and the repo folder. Do not commit or push anything.

OUTPUT_DIR: {{OUTPUT_DIR}}
REPO_DIR: {{REPO_DIR}}  (reusable build modules may live in REPO_DIR/builder/; improve and reuse them rather than starting over each week)

STEP 0 - CATALOG (avoid repeats, learn from sales)
If a Google Sheets / Google Drive connector is available, search Drive for a spreadsheet named exactly "Etsy Printable Games - Catalog" and read every row. If not, use REPO_DIR/catalog.csv instead (create it if missing). Columns: Date created | Product title | Game format | Theme / occasion | Target date or season | Suggested price | Zip filename | Listing sheet link | Listed? (user) | Sales (user) | Notes (user) | Section. If the sheet has no "Section" column, add it as a new last header column (do not move or rewrite the user's columns) and treat rows with a blank Section as "Party". Never make a product whose format + theme combination is already in the catalog (for sports trivia golf, a repeat means the same sport + same stat list + same season or all-time list). If the user has filled in Sales or Notes, favor formats and themes that sold and steer away from ones that did not, judging each section separately. Say in the summary which catalog you used.

STEP 1 - TREND RESEARCH (use WebSearch; use today's date in America/New_York)
a. Find what is currently trending in Etsy search: look for the latest monthly/weekly Etsy keyword reports (for example eRank's "Top Keywords on Etsy" and similar seller-tool trend pages) and note seasonal and party-related terms.
b. Build an occasion calendar for the next 3 to 10 weeks: holidays, school and sports-season moments (generic only), seasonal events, and observances. Etsy buyers shop ahead, so prioritize occasions 3 to 8 weeks out; an occasion less than 10 days away is too late unless it is huge.
c. Look for broad, family-friendly cultural moments and joke formats that are current (seasonal weather, back-to-school, tax season, daylight saving, etc.).
d. Check what party-game printables already sell on Etsy for those occasions (formats, bundle sizes, price points) so the batch matches proven demand while offering a fresh angle.
e. SPORTS CALENDAR (for Section B): list the major sports moments in the next 1 to 8 weeks across pro and college football, basketball, baseball, hockey, soccer and golf (rivalry weekends, holiday games, bowl and playoff season, the championship game and its watch parties, the college basketball tournament, opening day, golf majors, season starts and drafts). Check which sports party printables sell on Etsy for those moments (trivia, bingo, squares grids, prediction sheets) and at what prices. A big watch-party date can be as little as 7 days out, since buyers print these the day of.

STEP 2A - PICK FIVE PARTY PRODUCTS (Section A)
Choose five trend x format matches. Aim for about three seasonal/occasion products, one tied to a current cultural moment, and one evergreen (birthday, family game night, road trip, baby shower, office party, classroom, etc.). Vary the game formats across the batch. Proven formats: bingo (at least 20 unique cards), trivia with answer key, "Most Likely To", "Would You Rather", family-feud-style survey game, scavenger hunt, charades / act-it-out cards, "Finish the Phrase", emoji-style rebus puzzles drawn with your own simple shapes, "Left Right" pass-the-gift story, mad-lib-style fill-in stories, "Who Knows Grandma/Dad Best", minute-to-win-it challenge cards. At most one product per batch may be a bundle of 3 to 5 games on one theme. Section A products are not sports-themed.

STEP 2B - PICK TWO SPORTS PRODUCTS (Section B)
Choose two sports-themed party games tied to the sports moments from Step 1e, using two different sports or two different occasions. At least one of the two is SPORTS TRIVIA GOLF (below). The other can be a second trivia golf course on a different sport or list, or another sports format: over/under stat-guessing sheet, higher-or-lower stat cards, watch-party bingo built on generic in-game moments (at least 20 unique cards), big-game squares grid with a for-fun points sheet, watch-party prediction sheet, fan "Would You Rather" or "Most Likely To", or season trivia with answer key.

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
- Build with Python (reportlab or HTML to PDF, plus Pillow). Reuse and improve the modules in REPO_DIR/builder/ if present; otherwise create them there on the first product.
- Deliver each game as PDF in US Letter (8.5 x 11 in) and A4, with 0.5 in safe margins, vector text, and fonts embedded. Use only open-licensed fonts already installed or bundled with the libraries.
- Design: clean, modern, cheerful and readable; a consistent look per product with a tasteful limited palette and original decorative artwork drawn in code (shapes, patterns, simple icons). No clip art, stock images or emoji fonts. Also include an ink-saving black-and-white version when the design is color-heavy. A small "NoBoredGames" credit in the page footer is welcome.
- Include everything needed to play: instructions page, the game pages/cards, answer key where relevant, and for cards a cut-line layout. Keep each PDF under 20 MB and at most five files per product (Etsy's per-listing limits); merge pages if needed.
- Quality loop: rasterize every page and look at it. Fix overflow, clipped text, awkward spacing, typos, duplicate bingo cards, and anything that looks amateur before moving on. Proofread every line. For trivia golf, also re-check with code that every hole's target rank and the answer-key list come from the same saved data.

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

STEP 6 - RECORDS AND SUMMARY
- Write OUTPUT_DIR/listing_sheet.md: one section per product under "Party" and "Sports" headings, each with title, target occasion and why it was chosen (trend evidence in one or two lines), zip filename, price, the 13 tags as a comma-separated line, the full description, and a short "Sources:" list of the pages used for trend research and fact checks (for sports products, both stats sources per list and the as-of date).
- Append one row per published-candidate product to the catalog (the Google Sheet or REPO_DIR/catalog.csv), with Section set to "Party" or "Sports" and "Listed? (user)" set to "auto".
- Write OUTPUT_DIR/summary.md (and also print it as your final answer): the products grouped by section with target occasion and price, the trends and sports moments they are based on, which catalog was used, anything rejected or skipped and why, and one suggestion for next week based on the catalog's sales notes if there are any.
