import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch
from champions import ChampionCatalog
from sync_champions import pair, sync


class CatalogTests(unittest.TestCase):
    def test_offline(self):
        def locale(name):
            return dict(key="64",id="LeeSin",name=name,title="Title",passive={"name":"P"},
                        spells=[dict(id=k, name=k) for k in "QWER"])
        en, zh = locale("Lee Sin"), locale("\u76f2\u50e7")
        with tempfile.TemporaryDirectory() as directory, patch("sync_champions.build") as mock:
            folder = Path(directory)
            mock.return_value = {64:(en,zh)}
            for version in ("1.1.1","1.2.1"):
                sync(version, folder)
            with ChampionCatalog(folder=folder) as db:
                self.assertEqual(db.version,"1.2.1")
                self.assertEqual(db.get(64).skills["Q"].name_en,"Q")
                self.assertEqual(db.search("leesin")[0].name_zh, zh["name"])
                self.assertEqual(db.search(zh["name"])[0].slug, "LeeSin")
                self.assertIsNone(db.get(-1))
                self.assertNotEqual(db.get(64).portrait,db.get(64,"classic").portrait)
            with ChampionCatalog("1.1.1",folder) as db:
                self.assertEqual(db.get(64).version,"1.1.1")
        zh["key"]="42"
        with self.assertRaises(ValueError):
            pair({"LeeSin": en},{"LeeSin": zh})

