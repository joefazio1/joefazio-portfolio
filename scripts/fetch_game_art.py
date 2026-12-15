"""Download box art for each game on the Top 20 Video Games list.

Run by hand when the list changes:  python scripts/fetch_game_art.py

Reads the first list in src/pages/games.astro (the ranked one) and saves one
portrait cover (600x900) per game to src/assets/game-art/<slug>.jpg, where
Astro resizes it at build time. Covers come from SteamGridDB, a free,
community-made art library. The site never calls it at page load. Covers
already saved are skipped, so delete a file to fetch it again (or to swap a
cover you do not like for the next best one, see SKIP below).

Needs a free SteamGridDB API key in the .env file at the repo root:
    STEAMGRIDDB_API_KEY=...
.env is gitignored, so the key never reaches the public repo.
"""

import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "src" / "pages" / "games.astro"
OUT = ROOT / "src" / "assets" / "game-art"
API = "https://www.steamgriddb.com/api/v2"

# Entries that combine games, or whose list name differs from SteamGridDB's,
# searched under the game whose cover should show.
SEARCH_AS = {
    "Hades and Hades II": "Hades",
    "God of War and God of War Ragnarok": "God of War",
    "Pokemon Black Version 2": "Pokemon Black 2",
    "BioShock Infinite: The Complete Edition": "BioShock Infinite",
    "Batman: Arkham Trilogy": "Batman: Arkham Collection",
}

# How many top-rated covers to pass over for a game, when the best one is not
# the one Joe wants. Delete that game's file and rerun after changing this.
SKIP = {}


def api_key():
    for line in (ROOT / ".env").read_text(encoding="utf8").splitlines():
        if line.startswith("STEAMGRIDDB_API_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("No STEAMGRIDDB_API_KEY in .env")


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def get(path, key):
    req = urllib.request.Request(f"{API}{path}", headers={"Authorization": f"Bearer {key}", "User-Agent": "portfolio-art-script"})
    return json.load(urllib.request.urlopen(req, timeout=20))["data"]


def main():
    key = api_key()
    OUT.mkdir(parents=True, exist_ok=True)
    ranked = PAGE.read_text(encoding="utf8").split("];")[0]
    for title in re.findall(r"\{ title: (?:'(.+?)'|\"(.+?)\"),", ranked):
        title = title[0] or title[1]
        dest = OUT / f"{slug(title)}.jpg"
        if dest.exists():
            continue
        term = SEARCH_AS.get(title, title)
        games = get(f"/search/autocomplete/{urllib.parse.quote(term)}", key)
        if not games:
            print(f"--  {title}: no game found for '{term}'")
            continue
        game = games[0]
        q = urllib.parse.urlencode({"dimensions": "600x900", "types": "static", "mimes": "image/jpeg,image/png"})
        grids = get(f"/grids/game/{game['id']}?{q}", key)
        grids = grids[SKIP.get(title, 0):]
        if not grids:
            print(f"--  {title}: '{game['name']}' has no 600x900 cover")
            continue
        req = urllib.request.Request(grids[0]["url"], headers={"User-Agent": "portfolio-art-script"})
        data = urllib.request.urlopen(req, timeout=30).read()
        if grids[0]["mime"] == "image/png":
            # Keep every file a JPEG so the page can glob one extension.
            from io import BytesIO
            from PIL import Image
            img = Image.open(BytesIO(data)).convert("RGB")
            img.save(dest, "JPEG", quality=90)
        else:
            dest.write_bytes(data)
        print(f"OK  {title} -> {game['name']}")


if __name__ == "__main__":
    main()
