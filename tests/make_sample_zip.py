"""Build a small valid listing zip for testing:
python3 tests/make_sample_zip.py out.zip [--sports] [--bad] [--title "Some Title"]"""
import json
import sys
import zipfile

out = sys.argv[1]
sports = "--sports" in sys.argv
bad = "--bad" in sys.argv

desc = ("Winter Family Game Night Bingo - 30 unique cards for laughs at any holiday gathering.\n"
        "This game was designed by the shop owner with the help of AI tools.\n\n"
        "WHAT'S INCLUDED\n30 bingo cards, caller sheet, instructions.\n\n"
        "This is a digital download, no physical item is shipped.\nPersonal use only.\n")
if sports:
    desc += "Stats through Nov 2026.\nNot affiliated with or endorsed by any league, team or player.\n"

title = "Winter Bingo Printable Family Game Night, Holiday Party Game for Kids and Adults"
tags = ["winter bingo", "holiday party game", "family game night", "printable bingo", "kids party game",
        "christmas bingo", "winter party", "classroom game", "office party game", "instant download",
        "bingo cards", "party printable", "new year game"]
if "--title" in sys.argv:
    title = sys.argv[sys.argv.index("--title") + 1]
if bad:
    title = "NFL Trivia Golf"  # trademark in a sports title
    tags = tags[:12]

listing = {
    "title": title, "description": desc, "price": 4.5, "tags": tags, "quantity": 999,
    "who_made": "i_did", "when_made": "made_to_order", "is_supply": False, "should_auto_renew": True,
    "category_hint": "Party Games",
    "images": [{"file": f"listing_images/0{i}_img.jpg", "alt_text": f"Listing image {i}"} for i in range(1, 4)],
    "files": ["files_to_upload/game_letter.pdf", "files_to_upload/game_a4.pdf"],
}
jpg = b"\xff\xd8\xff\xe0" + b"0" * 2000 + b"\xff\xd9"
pdf = b"%PDF-1.4\n%mock\n%%EOF\n"
with zipfile.ZipFile(out, "w") as z:
    z.writestr("listing.json", json.dumps(listing))
    z.writestr("listing.txt", title)
    for im in listing["images"]:
        z.writestr(im["file"], jpg)
    for f in listing["files"]:
        z.writestr(f, pdf)
print(out)
