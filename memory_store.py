"""Single-threaded storage. All reads return detached snapshots."""
from copy import deepcopy

from models import Account, Player, normalize_profile


class MemoryRoster:
    def __init__(self):
        self._ids: dict[str, int] = {}
        self._records: dict[int, dict] = {}
        self._profiles: dict[int, tuple[str | None, str | None, str | None]] = {}
        self._accounts: dict[int, set[int]] = {}
        self._players: dict[int, set[int]] = {}
        self._next_player = 0

    def save(self, raw: dict, *, partial: bool = False) -> Account:
        """Full snapshots replace. Partial profiles only update supplied keys."""
        puuid = raw.get("puuid")
        if not isinstance(puuid, str) or not puuid.strip():
            raise ValueError("A non-empty puuid is required")
        snapshot = deepcopy(raw)
        aid = self._ids.get(puuid)
        if aid is None:
            aid = len(self._records)
            self._ids[puuid] = aid
            pid = self.create_player().local_id
            self._accounts[pid].add(aid)
            self._players[aid] = {pid}
        elif partial:
            snapshot = self._records[aid] | snapshot
        self._records[aid] = snapshot
        return self._account(aid)

    def _account(self, aid: int) -> Account:
        return Account(aid, deepcopy(self._records[aid]), tuple(sorted(self._players[aid])))

    def get(self, local_id: int) -> Account | None:
        return self._account(local_id) if local_id in self._records else None

    def get_by_puuid(self, puuid: str) -> Account | None:
        aid = self._ids.get(puuid)
        return None if aid is None else self._account(aid)

    def _player(self, pid: int) -> Player:
        name, gender, discord_id = self._profiles[pid]
        return Player(pid, name, tuple(sorted(self._accounts[pid])), gender, discord_id)

    def players(self) -> list[Player]:
        return [self._player(pid) for pid in self._profiles]

    def accounts(self) -> list[Account]:
        return [self._account(aid) for aid in self._records]

    def create_player(self, name=None, gender=None, discord_id=None) -> Player:
        pid = self._next_player
        self._profiles[pid] = normalize_profile(name, gender, discord_id)
        self._accounts[pid] = set()
        self._next_player += 1
        return self._player(pid)

    def edit_player(self, player_id, *, name, gender, discord_id) -> Player:
        if player_id not in self._profiles:
            raise KeyError(player_id)
        self._profiles[player_id] = normalize_profile(name, gender, discord_id)
        return self._player(player_id)

    def get_player(self, player_id: int) -> Player | None:
        return self._player(player_id) if player_id in self._profiles else None

    def rename_player(self, player_id: int, name: str | None) -> Player:
        if player_id not in self._profiles:
            raise KeyError(player_id)
        _, gender, dc = self._profiles[player_id]
        self._profiles[player_id] = normalize_profile(name, gender, dc)
        return self._player(player_id)

    def link(self, player_id: int, account_id: int) -> None:
        accounts = self._accounts[player_id]
        players = self._players[account_id]
        accounts.add(account_id)
        players.add(player_id)

    def unlink(self, player_id: int, account_id: int) -> None:
        players = self._players[account_id]
        if player_id not in players:
            raise KeyError(player_id)
        if len(players) == 1:
            raise ValueError("An account needs at least one player")
        players.remove(player_id)
        self._accounts[player_id].remove(account_id)

    def merge_players(self, keep_id: int, remove_id: int) -> Player:
        """Move all links to keep_id and retain its profile."""
        if keep_id == remove_id or keep_id not in self._profiles:
            raise ValueError("Expected two distinct existing players")
        for aid in self._accounts[remove_id]:
            self.link(keep_id, aid)
            self._players[aid].remove(remove_id)
        del self._accounts[remove_id]
        del self._profiles[remove_id]
        return self._player(keep_id)


    def snapshot(self):
        return self.players(), self.accounts()

    def transfer(self, player_id, account_id):
        self.link(player_id, account_id)
        for other in self._players[account_id] - {player_id}:
            self.unlink(other, account_id)
