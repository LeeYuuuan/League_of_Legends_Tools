# Accounts and players

Python 3.10+ with no external dependencies. Run from the repository root.
Start League Client and sign in. Set LCU_LOCKFILE to the full lockfile path
or pass it to LcuClient. Keep the same store across notebook cells.

```python
from lcu import LcuClient
from roster import MemoryRoster, RosterStore, sync_current_account

store: RosterStore = MemoryRoster()
client = LcuClient("D:/RIOT/Riot Games/League of Legends/lockfile")
account = sync_current_account(client, store)
player = store.get_player(account.player_ids[0])
print(account.username, account.tag_line, account.level)
```

Call sync_current_account again after switching accounts. Each request reads
the current lockfile. The adapter sends credentials only to loopback and
disables certificate verification for that local connection. Use a trusted
lockfile. HttpClient verifies HTTPS by default and never follows redirects.
Use get(path), post(path, data) or request(method, path, data=...) for JSON.
A successful empty response returns None. HttpError exposes status.

## Storage contract

- Account is a detached snapshot keyed by PUUID. Local IDs
  start at zero. Read via get(local_id) or get_by_puuid(puuid). Missing
  reads return None. Refresh snapshots after changes.
- raw retains the full input including unknown fields. Convenience properties
  include username (gameName with displayName fallback), tag_line,
  profile_icon_id, level, level_progress_percent, xp_since_last_level and
  xp_until_next_level. Missing numeric values return None.
- save(raw) replaces the full profile. For other providers map fields to
  the same account keys first. Use save(profile, partial=True) for sparse
  data. Supplied keys overwrite, including explicit None. Omit unknown
  fields and match-specific stats. Never use display names as keys.
- New accounts get one unnamed player. Player IDs and account IDs are
  separate. Never infer a match's actual player from list order.
- MemoryRoster is for temporary sessions and tests. To share the clients'
  persistent roster use SQLiteRoster() from sqlite_store and call close()
  when done. Use transfer(player_id, account_id) for exclusive ownership.
  snapshot() returns players and accounts in one read transaction.

## Relationship examples with synthetic records

```python
demo = MemoryRoster()
a = demo.save({"puuid": "a"})
b = demo.save({"puuid": "b"})
c = demo.save({"puuid": "c"})
pid = a.player_ids[0]
demo.rename_player(pid, "Lee")
demo.merge_players(pid, b.player_ids[0])  # Retire b's placeholder, keep Lee.
demo.link(pid, c.local_id)                # Share c with its original player.
assert demo.get_player(pid).account_ids == (0, 1, 2)
assert demo.get(c.local_id).player_ids == (0, 2)
demo.unlink(pid, c.local_id)              # Preserve at least one player per account.
```

Run offline tests with `python -B -m unittest -v`.
