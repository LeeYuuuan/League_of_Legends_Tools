# League roster

Run `python client.py` with Python 3.10+ and Tk. Set LCU_LOCKFILE if the
default Windows installation path differs. Startup and manual sync read
only the current local summoner. Both clients persist local data in SQLite. Discord IDs are optional strings.

Create a player with +. Search by nickname or Riot ID. Manage links adds
shared access, removes a link or transfers an account to one player.
Transfer keeps the previous profile even when empty.

Use SQLiteRoster from sqlite_store.py. The old users.py imports remain for notebooks.
Player.account_ids contains references only. Call store.get(id) for current
account fields. Use store.edit_player(id, name=..., gender=..., discord_id=...)
to replace profile fields. Blank values become None.

career.py computes records from supplied Participation rows. Use globally
unique match IDs and one consistent result per participation. Explicit
player attribution takes precedence. Unknown players on shared accounts
are excluded. Unattributed rows on solo accounts use current links, so
capture historical attribution before transfers or merges. No match
ingestion is connected to the desktop yet.

For desktop JPG icons use .venv/Scripts/python.exe client.py on Windows.
Install requirements.txt in that environment first. Without Pillow the
desktop falls back to initials. Both clients reuse the icons folder beside
roster.sqlite3. Player portraits use the first linked account with an icon ID.
