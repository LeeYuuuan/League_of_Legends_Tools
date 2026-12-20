import unittest
from unittest.mock import Mock

from roster import MemoryRoster
from web_client import Session


class WebTests(unittest.TestCase):
    def setUp(self):
        source = Mock()
        source.current_account.return_value = dict(puuid="private", gameName="Test", accountId=12)
        self.session = Session(MemoryRoster(), source)

    def test_sync(self):
        view = self.session.apply("sync", {})
        self.assertNotIn("private", str(view))
        self.assertNotIn("accountId", str(view))
        self.assertEqual(len(self.session.apply("sync", {})["players"]), 1)

    def test_edit_and_transfer(self):
        run = self.session.apply
        run("sync", {})
        run("profile", {"name": "A"})
        data = {"player": 1, "account": 0}
        self.assertEqual(run("link", data)["accounts"][0]["players"], (0, 1))
        self.assertEqual(run("unlink", data)["accounts"][0]["players"], (0,))
        self.assertEqual(run("transfer", data)["accounts"][0]["players"], (1,))
        self.assertEqual(run("profile", {"player": 1, "name": "B"})["players"][1]["name"], "B")
        with self.assertRaises(ValueError):
            run("unlink", data)

