"""Export the active catalog for browsing without a server."""
import json
from pathlib import Path
from champions import ChampionCatalog


def render(folder=None):
    with ChampionCatalog(folder=folder) as db:
        items = []
        for mode in ("standard", "classic"):
            for c in db.search(mode=mode):
                items.append(dict(id=c.champion_id, slug=c.slug, mode=mode,
                                  en=c.name_en, zh=c.name_zh, title=c.title_zh,
                                  tags=c.en["tags"], base=f"{c.version}/{mode}/{c.champion_id}-",
                                  skills=[dict(slot=k, en=s.en, zh=s.zh) for k,s in c.skills.items()]))
        page = Path(__file__).with_name("champion_guide.html").read_text(encoding="utf-8-sig")
        data = json.dumps(items, ensure_ascii=False).replace("<", r"\u003c")
        return db.folder, page.replace("__PATCH__", db.version).replace("__DATA__", data)


def export(folder=None):
    directory, page = render(folder)
    output = directory / "index.html"
    output.write_text(page, encoding="utf-8")
    return output


if __name__ == "__main__":
    print(export())

