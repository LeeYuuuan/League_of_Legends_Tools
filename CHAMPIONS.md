# Peekly champion catalog

From the repository root use the virtual environment with Pillow installed.
Run python sync_champions.py --version 16.24.1 to download a patch.
Omit --version for the latest Data Dragon release. Run python champion_guide.py
to rebuild the local offline HTML guide. No developer API key is required.

The catalog and 48px PNGs live under %LOCALAPPDATA%/LeagueTools/champions,
separate from personal data. Both languages are stored without transformation.
For the standard roster use int(key) as champion_id. Keep mode and patch
with match records. Data Dragon id is the string slug, not the match ID.
Classic uses separate assets. An unavailable version is never silently substituted.

    from champions import ChampionCatalog
    with ChampionCatalog("16.24.1") as catalog:
        champion = catalog.get(64)
        print(champion.name_en, champion.name_zh, champion.title_zh)
        print(champion.skills["Q"].zh["description"])
        print(champion.skills["Q"].en["cooldown"])
        print(champion.portrait, champion.skills["Q"].icon)
        print(catalog.search("Lee Sin"))

Use .en and .zh on Champion or Skill for the original fields. P is passive.
QWER are the four base spell entries. Tooltips may contain unresolved variables.
Range, costs and effects may be placeholders. Do not infer exact damage,
transformed spell data or in-match cooldowns from these fields alone.
Source https://developer.riotgames.com/docs/lol/#data-dragon

