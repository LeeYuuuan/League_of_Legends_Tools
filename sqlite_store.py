"""Persistent roster shared by local clients. Use one connection per thread."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3

from models import Account, Player, normalize_profile


def default_path():
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share")
    return base / "LeagueTools" / "roster.sqlite3"


SCHEMA = """
BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    puuid TEXT NOT NULL UNIQUE,
    raw TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS players (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    gender TEXT,
    discord_id TEXT
);
CREATE TABLE IF NOT EXISTS links (
    player INTEGER NOT NULL REFERENCES players(id) ON DELETE CASCADE,
    account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    PRIMARY KEY(player, account)
);
CREATE INDEX IF NOT EXISTS by_account ON links(account, player);
PRAGMA user_version = 1;
COMMIT;
"""


class SQLiteRoster:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=8, isolation_level=None)
        try:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("PRAGMA journal_mode=WAL")
            version = self.db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                self.db.executescript(SCHEMA)
            elif version != 1:
                raise RuntimeError("Unsupported roster schema")
        except Exception:
            self.close()
            raise

    @property
    def revision(self):
        external = self.db.execute("PRAGMA data_version").fetchone()[0]
        return f"{external}-{self.db.total_changes}"

    def close(self):
        self.db.close()

    @contextmanager
    def _transaction(self, *, write=True):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield

    def _new_player(self, fields):
        # Explicit zero for the first player. AUTOINCREMENT prevents ID reuse.
        return self.db.execute("""
            INSERT INTO players(id,name,gender,discord_id)
            VALUES (CASE WHEN NOT EXISTS(SELECT 1 FROM players) THEN 0 END,?,?,?)
        """, fields).lastrowid

    def save(self, raw, *, partial=False):
        key = raw.get("puuid")
        if not isinstance(key, str) or not key.strip():
            raise ValueError("A non-empty puuid is required")
        with self._transaction():
            row = self.db.execute("SELECT id,raw FROM accounts WHERE puuid=?", (key,)).fetchone()
            if row is None:
                aid = self.db.execute("SELECT coalesce(max(id)+1,0) FROM accounts").fetchone()[0]
                self.db.execute("INSERT INTO accounts VALUES(?,?,?)",
                                (aid, key, json.dumps(raw, ensure_ascii=False, allow_nan=False)))
                self.link(self._new_player((None, None, None)), aid)
            else:
                aid, previous = row
                if partial:
                    raw = json.loads(previous) | raw
                payload = json.dumps(raw, ensure_ascii=False, allow_nan=False)
                if previous != payload:
                    self.db.execute("UPDATE accounts SET raw=? WHERE id=?", (payload, aid))
            return self.get(aid)

    def _accounts(self, where="", params=()):
        rows = self.db.execute("""
            SELECT id,raw,(SELECT group_concat(player) FROM links WHERE account=accounts.id)
            FROM accounts """ + where + " ORDER BY id", params)
        return [Account(i, json.loads(raw), self._ids(ids)) for i, raw, ids in rows]

    @staticmethod
    def _ids(values):
        return tuple(sorted(map(int, values.split(",")))) if values else ()

    def _players(self, where="", params=()):
        rows = self.db.execute("""
            SELECT id,name,gender,discord_id,
                   (SELECT group_concat(account) FROM links WHERE player=players.id)
            FROM players """ + where + " ORDER BY id", params)
        return [Player(i, name, self._ids(ids), gender, dc) for i, name, gender, dc, ids in rows]

    def accounts(self):
        return self._accounts()

    def players(self):
        return self._players()

    def snapshot(self):
        with self._transaction(write=False):
            return self.players(), self.accounts()

    def get(self, local_id):
        return next(iter(self._accounts("WHERE id=?", (local_id,))), None)

    def get_by_puuid(self, puuid):
        return next(iter(self._accounts("WHERE puuid=?", (puuid,))), None)

    def get_player(self, player_id):
        return next(iter(self._players("WHERE id=?", (player_id,))), None)

    def create_player(self, name=None, gender=None, discord_id=None):
        with self._transaction():
            return self.get_player(self._new_player(normalize_profile(name, gender, discord_id)))

    def edit_player(self, player_id, *, name, gender, discord_id):
        fields = normalize_profile(name, gender, discord_id)
        with self._transaction():
            if not self.db.execute("UPDATE players SET name=?,gender=?,discord_id=? WHERE id=?",
                                   (*fields, player_id)).rowcount:
                raise KeyError(player_id)
            return self.get_player(player_id)

    def rename_player(self, player_id, name):
        with self._transaction():
            if not self.db.execute("UPDATE players SET name=? WHERE id=?",
                                   ((name or "").strip() or None, player_id)).rowcount:
                raise KeyError(player_id)
            return self.get_player(player_id)

    def link(self, player_id, account_id):
        try:
            self.db.execute("INSERT OR IGNORE INTO links VALUES(?,?)", (player_id, account_id))
        except sqlite3.IntegrityError as exc:
            raise KeyError((player_id, account_id)) from exc

    def unlink(self, player_id, account_id):
        with self._transaction():
            if not self.db.execute("DELETE FROM links WHERE player=? AND account=?",
                                   (player_id, account_id)).rowcount:
                raise KeyError(player_id)
            if not self.db.execute("SELECT 1 FROM links WHERE account=?", (account_id,)).fetchone():
                raise ValueError("An account needs at least one player")

    def transfer(self, player_id, account_id):
        with self._transaction():
            self.link(player_id, account_id)
            self.db.execute("DELETE FROM links WHERE account=? AND player<>?", (account_id, player_id))

    def merge_players(self, keep_id, remove_id):
        with self._transaction():
            if keep_id == remove_id or self.get_player(keep_id) is None:
                raise ValueError("Expected two distinct existing players")
            self.db.execute("""INSERT OR IGNORE INTO links(player,account)
                               SELECT ?,account FROM links WHERE player=?""", (keep_id, remove_id))
            if not self.db.execute("DELETE FROM players WHERE id=?", (remove_id,)).rowcount:
                raise KeyError(remove_id)
            return self.get_player(keep_id)

