import unittest
from users import MemoryUserStore


class UserTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryUserStore()

    def test_snapshot(self):
        raw = dict(puuid="a", gameName="Lee", displayName="old", tagLine="NA1",
                   profileIconId=12, summonerLevel=30, percentCompleteForNextLevel=0,
                   xpSinceLastLevel=0, xpUntilNextLevel=100, extra={"keep": True})
        u = self.store.save(raw)
        self.assertEqual(u.raw, raw)
        self.assertEqual((u.username, u.tag_line, u.profile_icon_id, u.level,
                          u.level_progress_percent, u.xp_since_last_level,
                          u.xp_until_next_level), ("Lee", "NA1", 12, 30, 0, 0, 100))
        raw["extra"].clear()
        self.assertTrue(u.raw["extra"]["keep"])
        u.raw.clear()
        self.assertTrue(self.store.get(0).raw["extra"]["keep"])

    def test_identity(self):
        a = self.store.save(dict(puuid="a", displayName="old"))
        b = self.store.save(dict(puuid="b", displayName="old"))
        self.assertEqual((a.local_id, b.local_id, a.username), (0, 1, "old"))
        updated = self.store.save(dict(puuid="a", gameName="new"))
        self.assertEqual(updated.local_id, 0)
        self.assertEqual(self.store.get(0).username, "new")
        self.assertEqual(self.store.get_by_puuid("a"), updated)

    def test_missing(self):
        for value in (None, "", "  "):
            with self.assertRaises(ValueError):
                self.store.save(dict(puuid=value))
        self.assertEqual(self.store.save({"puuid": "ok"}).local_id, 0)
        self.assertIsNone(self.store.get(-1))
        self.assertIsNone(self.store.get(1))
        self.assertIsNone(self.store.get_by_puuid("missing"))
