"""Download cover art for each album on the Top 25 that is not in the collection.

Run by hand when the list changes:  python scripts/fetch_album_covers.py

Reads the first list in src/pages/albums.astro (the ranked one). Albums with
an `owned` slug already have a cover in src/assets/covers/ from the record
collection, so they are skipped. The rest are looked up in Apple's free
iTunes Search API (no key), or Deezer's when Apple has no match, and saved
to src/assets/album-covers/<slug>.jpg, where Astro resizes them at build
time. The site never calls Apple or Deezer at page load. Covers already saved are skipped, so delete a file to fetch it again.
"""

import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "src" / "pages" / "albums.astro"
OUT = ROOT / "src" / "assets" / "album-covers"


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def norm(s):
    # Drop "(Deluxe)" and the like, then compare letters and digits only.
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s.lower())
    return re.sub(r"[^a-z0-9]", "", s)


def get(url):
    # Apple rate-limits bursts (HTTP 429), so back off and retry.
    for _ in range(6):
        try:
            return json.load(urllib.request.urlopen(url, timeout=20))
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(30)
    raise SystemExit("Still rate limited; try again in a few minutes.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ranked = PAGE.read_text(encoding="utf8").split("];")[0]
    # One entry per `{ title: ... }`; `owned` sits between the title and artist.
    for entry in re.findall(r"\{ title: .*?year: \d{4}", ranked, re.S):
        title = re.search(r"title: (['\"])(.+?)\1", entry).group(2)
        artist = re.search(r"artist: (['\"])(.+?)\1", entry).group(2)
        if "owned:" in entry:
            continue
        dest = OUT / f"{slug(title)}.jpg"
        if dest.exists():
            continue
        want, who = norm(title), norm(artist)
        bare = re.sub(r"\s*\(.*?\)", "", title)
        url = name = None

        # Apple first. The artist must match too, so a same-named single by
        # someone else cannot win.
        q = urllib.parse.urlencode({"term": f"{artist} {bare}", "entity": "album", "limit": 50})
        results = [r for r in get(f"https://itunes.apple.com/search?{q}")["results"] if who in norm(r["artistName"])]
        hit = next((r for r in results if norm(r["collectionName"]) == want), None) or next(
            (r for r in results if norm(r["collectionName"]).startswith(want[:8])), None
        )
        if hit:
            # Apple serves any size by editing the URL; 600px is plenty for a thumbnail.
            url, name = hit["artworkUrl100"].replace("100x100bb", "600x600bb"), hit["collectionName"]
        else:
            q = urllib.parse.urlencode({"q": f"{artist} {bare}"})
            results = [r for r in get(f"https://api.deezer.com/search/album?{q}")["data"] if who in norm(r["artist"]["name"])]
            hit = next((r for r in results if norm(r["title"]) == want), None) or next(
                (r for r in results if norm(r["title"]).startswith(want[:8])), None
            )
            if hit:
                url, name = hit["cover_xl"], hit["title"] + " [Deezer]"
        if not url:
            print(f"--  {title} ({artist}): no match")
            continue
        urllib.request.urlretrieve(url, dest)
        print(f"OK  {title} -> {name}")
        time.sleep(1)


if __name__ == "__main__":
    main()
