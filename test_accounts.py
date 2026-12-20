import unittest
from unittest.mock import patch

from http_client import HttpClient, HttpError
from lcu import LcuClient
from users import MemoryUserStore, sync_current_user


class AccountTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryUserStore()

    def test_switch_and_partial(self):
        client = LcuClient("unused")
        with patch.object(client, "get", side_effect=[
            {"puuid": "a", "summonerLevel": 10},
            {"puuid": "b"},
            {"puuid": "a", "summonerLevel": 12},
        ]) as get:
            accounts = [sync_current_user(client, self.store) for _ in range(3)]
            get.assert_called_with("/lol-summoner/v1/current-summoner")
        self.assertEqual([a.local_id for a in accounts], [0, 1, 0])
        a = self.store.save({"puuid": "a", "gameName": "New"}, partial=True)
        self.assertEqual((a.level, a.username, a.player_ids), (12, "New", (0,)))

    def test_relationships(self):
        s = self.store
        for key in "abc":
            s.save({"puuid": key})
        self.assertIsNone(s.get_player(0).name)
        s.rename_player(0, "Lee")
        s.link(0, 1)
        s.link(0, 1)
        self.assertEqual(s.get(1).player_ids, (0, 1))
        s.unlink(0, 1)
        with self.assertRaises(ValueError):
            s.unlink(1, 1)
        s.link(2, 1)
        player = s.merge_players(0, 1)
        self.assertEqual((player.name, player.account_ids), ("Lee", (0, 1)))
        self.assertIsNone(s.get_player(1))
        self.assertEqual(s.save({"puuid": "b"}).player_ids, (0, 2))
        self.assertEqual(s.save({"puuid": "d"}).player_ids, (3,))

    @patch("lcu.Path.read_text")
    @patch("http_client.HTTPSConnection")
    def test_session_refresh(self, connect, read):
        read.side_effect = ["LeagueClient:1:5000:mock:https", "LeagueClient:2:5001:fake:https"]
        response = connect.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"puuid":"a"}'
        client = LcuClient("unused")
        for port in (5000, 5001):
            self.assertEqual(client.current_account()["puuid"], "a")
            self.assertEqual(connect.call_args.args, ("127.0.0.1", port))

    @patch("http_client.HTTPSConnection")
    def test_http(self, connect):
        client = HttpClient("https://example.org")
        with self.assertRaises(ValueError):
            client.get("//example.com")
        conn = connect.return_value
        response = conn.getresponse.return_value
        response.status = 204
        response.read.return_value = b""
        self.assertIsNone(client.post("/items", {"x": 1}))
        self.assertEqual(conn.request.call_args.kwargs["body"], b'{"x": 1}')
        response.status = 302
        with self.assertRaises(HttpError):
            client.get("/redirect")
        self.assertEqual(connect.call_count, 2)
        self.assertEqual(conn.close.call_count, 2)

