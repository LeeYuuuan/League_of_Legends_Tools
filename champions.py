"""Offline access to versioned Riot champion data."""
from dataclasses import dataclass, field
import json
from pathlib import Path
import sqlite3

from sqlite_store import default_path


@dataclass(frozen=True)
class Skill:
    slot: str
    icon: Path
    en: dict = field(repr=False)
    zh: dict = field(repr=False)

    @property
    def name_en(self):
        return self.en["name"]

    @property
    def name_zh(self):
        return self.zh["name"]


@dataclass(frozen=True)
class Champion:
    champion_id: int
    slug: str
    mode: str
    version: str
    name_en: str
    name_zh: str
    title_zh: str
    portrait: Path
    skills: dict[str, Skill] = field(repr=False)
    en: dict = field(repr=False)
    zh: dict = field(repr=False)


class ChampionCatalog:
    def __init__(self, version=None, folder=None):
        self.folder = Path(folder) if folder else default_path().parent / "champions"
        path = self.folder / "catalog.sqlite3"
        if not path.is_file():
            raise FileNotFoundError("Run sync_champions.py first")
        self.db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        self.db.row_factory = sqlite3.Row
        self.version = version or self.db.execute(
            "SELECT value FROM settings WHERE key='active'").fetchone()[0]
        if not self.db.execute("SELECT 1 FROM champions WHERE version=?", (self.version,)).fetchone():
            self.close()
            raise LookupError(f"No data for {self.version}")

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _decode(self, row):
        cid, mode = row["champion_id"], row["mode"]
        base = self.folder / self.version / mode
        en, zh = json.loads(row["en"]), json.loads(row["zh"])
        skills = {slot: Skill(slot, base / f"{cid}-{slot}.png", a, b)
                  for slot, a, b in zip("PQWER", [en["passive"], *en["spells"]],
                                        [zh["passive"], *zh["spells"]], strict=True)}
        return Champion(cid, row["slug"], mode, self.version, en["name"], zh["name"],
                        zh["title"], base / f"{cid}-portrait.png", skills, en, zh)

    def get(self, champion_id: int, mode="standard") -> Champion | None:
        row = self.db.execute("SELECT * FROM champions WHERE version=? AND mode=? AND champion_id=?",
                              (self.version, mode, champion_id)).fetchone()
        return self._decode(row) if row else None

    def search(self, query="", mode="standard") -> list[Champion]:
        rows = self.db.execute("""
            SELECT * FROM champions WHERE version=? AND mode=? AND
            (instr(lower(slug),lower(?)) OR instr(lower(name_en),lower(?))
             OR instr(name_zh,?) OR instr(title_zh,?) OR CAST(champion_id AS TEXT)=?)
            ORDER BY name_en
        """, (self.version, mode, *([str(query).strip()] * 5)))
        return [self._decode(row) for row in rows]

