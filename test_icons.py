import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from icons import profile_icon
from lcu import LcuClient


class IconTests(unittest.TestCase):
    def test_cache_and_fallback(self):
        source = Mock()
        source.profile_icon.side_effect = [b"\xff\xd8\xffimage", OSError(), b"bad"]
        with TemporaryDirectory() as folder:
            data = profile_icon(source, 0, folder)
            self.assertTrue(data)
            self.assertEqual(profile_icon(source, 0, folder), data)
            source.profile_icon.assert_called_once_with(0)
            for key in (1, 2, None, -1, "../x"):
                self.assertIsNone(profile_icon(source, key, folder))

    @patch("lcu.Path.read_text", return_value="LeagueClient:1:5000:mock:https")
    @patch("http_client.HTTPSConnection")
    def test_binary(self, connection, read):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b"\xff\xd8\xff"
        self.assertEqual(LcuClient("unused").profile_icon(4), response.read.return_value)
        self.assertEqual(connection.return_value.request.call_args.args[1],
                         "/lol-game-data/assets/v1/profile-icons/4.jpg")

