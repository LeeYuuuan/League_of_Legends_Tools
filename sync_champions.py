"""Build a versioned offline catalog from Riot Data Dragon."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from io import BytesIO
import json
import re
import sqlite3
from time import sleep

from PIL import Image

from http_client import HttpClient
from sqlite_store import default_path

CDN = HttpClient("https://ddragon.leagueoflegends.com", timeout=30)


def download(path, binary=False):
    for attempt in range(3):
        try:
            return CDN.get(path, binary=binary)
        except OSError:
            if attempt == 2:
                raise
            sleep(1 + attempt)


def pair(en, zh):
    if not en or en.keys() != zh.keys():
        raise ValueError("Locale rosters differ")
    rows = {}
    for slug, english in en.items():
        chinese = zh[slug]
        cid = int(english["key"])
        if cid in rows or int(chinese["key"]) != cid or cid <= 0:
            raise ValueError(f"Invalid champion key: {slug}")
        for item in (english, chinese):
            if item["id"] != slug or len(item["spells"]) != 4 or not item["passive"]:
                raise ValueError(f"Incomplete champion: {slug}")
        if [s["id"] for s in english["spells"]] != [s["id"] for s in chinese["spells"]]:
            raise ValueError(f"Spell order mismatch: {slug}")
        rows[cid] = (english, chinese)
    return rows


def build(version, folder, mode, pool):
    suffix = "mode/classic/" if mode == "classic" else ""
    base = f"/cdn/{version}"
    def data(locale):
        return download(f"{base}/data/{locale}/{suffix}championFull.json")["data"]

    records = pair(data("en_US"), data("zh_CN"))
    print(mode, len(records), flush=True)
    target = folder / version / mode
    target.mkdir(parents=True, exist_ok=True)
    sprites = set()
    for champion, _ in records.values():
        for item in [champion, champion["passive"], *champion["spells"]]:
            sprites.add(item["image"]["sprite"])

    def sheet(name):
        raw = download(f"{base}/img/{suffix}sprite/{name}", True)
        with Image.open(BytesIO(raw)) as image:
            return name, image.convert("RGBA")

    sheets = dict(pool.map(sheet, sorted(sprites)))
    for cid, (champion, _) in records.items():
        for slot, item in zip(("portrait", "P", "Q", "W", "E", "R"),
                              [champion, champion["passive"], *champion["spells"]]):
            meta = item["image"]
            x, y, w, h = (meta[k] for k in ("x", "y", "w", "h"))
            image = sheets[meta["sprite"]].crop((x, y, x+w, y+h))
            if not image.getbbox():
                raise ValueError(f"Missing {mode}/{cid}/{slot}")
            image.save(target / f"{cid}-{slot}.png")
    return records


def sync(version=None, folder=None):
    version = version or download("/api/versions.json")[0]
    if not re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", version):
        raise ValueError("Expected a Data Dragon version such as 16.24.1")
    folder = folder or default_path().parent / "champions"
    print(version, flush=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        groups = {mode: build(version, folder, mode, pool) for mode in ("standard", "classic")}
    with closing(sqlite3.connect(folder / "catalog.sqlite3")) as db, db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS champions(
                version TEXT, mode TEXT, champion_id INTEGER, slug TEXT,
                name_en TEXT, name_zh TEXT, title_zh TEXT, en TEXT, zh TEXT,
                PRIMARY KEY(version,mode,champion_id)
            );
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        """)
        db.execute("DELETE FROM champions WHERE version=?", (version,))
        for mode, records in groups.items():
            db.executemany("INSERT INTO champions VALUES(?,?,?,?,?,?,?,?,?)", (
                (version, mode, cid, en["id"], en["name"], zh["name"], zh["title"],
                 json.dumps(en, ensure_ascii=False), json.dumps(zh, ensure_ascii=False))
                for cid, (en, zh) in records.items()))
        db.execute("INSERT OR REPLACE INTO settings VALUES('active',?)", (version,))
    print("Saved", folder, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version")
    sync(parser.parse_args().version)

