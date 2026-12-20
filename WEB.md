# Roster web prototype

Run `python web_client.py` in the repository. Open http://127.0.0.1:8766/
if the browser does not open. Ctrl+C stops the server. No extra packages.

The app binds only to loopback. Use on a trusted local machine. The desktop
and browser share a SQLite file. Active views check for changes every 1.5s.
Changes are displayed after open edit dialogs close.

The page tries the current LCU account once per server startup.
Set LCU_LOCKFILE for a custom installation. Use Sync account after switching.
The browser receives display fields only. The server reads the lockfile.

Use + to create a player, click Edit profile for optional fields, or Manage
links to share or transfer an account. A transfer removes all previous links
to other players, retaining their profiles. Peekly uses LCU profile icons with initials as a fallback.


Use Champions to open the active catalog and Roster to return.
