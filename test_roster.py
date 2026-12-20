import unittest
from career import Participation, account_record, player_record
from roster import MemoryRoster


class RosterTests(unittest.TestCase):
    def test_player(self):
        store = MemoryRoster()
        p = store.create_player("  \u7403\u7403 nim ", "F", "123456789012345678")
        self.assertEqual(p.name, "\u7403\u7403 nim")
        self.assertEqual(store.rename_player(p.local_id, "nim").discord_id, p.discord_id)
        with self.assertRaises(ValueError):
            store.edit_player(p.local_id, name=None, gender=None, discord_id="abc")
        self.assertEqual(store.get_player(p.local_id).gender, "F")
        a = store.save({"puuid": "a"})
        store.link(p.local_id, a.local_id)
        store.unlink(a.player_ids[0], a.local_id)
        self.assertEqual(store.get(a.local_id).player_ids, (p.local_id,))

    def test_records(self):
        s = MemoryRoster()
        for key in "abc":
            s.save({"puuid": key})
        s.merge_players(0, 1)
        s.link(0, 2)
        rows = [Participation("1", 0, True), Participation("2", 1, False),
                Participation("3", 2, True), Participation("4", 2, True, 0),
                Participation("5", 2, False, 2), Participation("1", 0, True)]
        self.assertEqual(account_record(s.get(2), rows).games, 3)
        record = player_record(s.get_player(0), s.accounts(), rows)
        self.assertEqual(record.games, 3)
        self.assertEqual(record.win_rate, 2 / 3)
        self.assertIsNone(account_record(s.get(0), []).win_rate)

