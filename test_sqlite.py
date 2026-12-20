import tempfile
import unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import test_users
from sqlite_store import SQLiteRoster
from web_client import Session


class DatabaseTests(test_users.UserTests):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"
        self.store = SQLiteRoster(self.path)
        self.addCleanup(self.store.close)

    def test_web_desktop_restart(self):
        s = self.store
        with closing(SQLiteRoster(self.path)) as other:
            web = Session(other, None)
            rev = other.revision
            s.save(dict(puuid="x", summonerLevel=7))
            self.assertNotEqual(rev, other.revision)
            self.assertEqual(web.view()["accounts"][0]["level"], 7)
            rev = s.revision
            web.apply("profile", dict(player=0, name="\u7403\u7403 nim", discord_id="123456789012345678"))
            self.assertNotEqual(s.revision, rev)
            self.assertEqual(s.get_player(0).name, "\u7403\u7403 nim")
        s.close()
        with closing(SQLiteRoster(self.path)) as db:
            self.assertEqual(db.get_player(0).discord_id, "123456789012345678")
            self.assertEqual(db.save(dict(puuid="x",gameName="One"),partial=True).level, 7)

    def test_links(self):
        s = self.store
        s.save({"puuid": "a"})
        s.save({"puuid": "b"})
        s.link(0, 1)
        s.link(0, 1)
        self.assertEqual(s.get(1).player_ids,(0,1))
        s.transfer(0, 1)
        with self.assertRaises(ValueError):
            s.unlink(0, 1)
        with self.assertRaises(KeyError):
            s.transfer(9, 1)
        self.assertEqual(s.get(1).player_ids, (0,))
        s.link(1, 0)
        self.assertEqual(s.merge_players(0, 1).account_ids, (0, 1))
        self.assertEqual(s.create_player().local_id, 2)

    def test_concurrent_save(self):
        def save(i):
            with closing(SQLiteRoster(self.path)) as s:
                return s.save({"puuid":"a", str(i):i},partial=True).local_id
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(save, range(12))), [0]*12)
        self.assertEqual(len(self.store.players()),1)
        self.assertEqual(len(self.store.get(0).raw),13)

