"""Derive records from match participation, without storing player totals."""
from dataclasses import dataclass
from typing import Iterable

from models import Account, Player


@dataclass(frozen=True)
class Participation:
    match_id: str
    account_id: int
    won: bool
    player_id: int | None = None


@dataclass(frozen=True)
class Record:
    games: int
    wins: int

    @property
    def win_rate(self):
        return self.wins / self.games if self.games else None


def account_record(account: Account, rows: Iterable[Participation]) -> Record:
    games = {r.match_id: r.won for r in rows if r.account_id == account.local_id}
    return Record(len(games), sum(games.values()))


def player_record(player: Player, accounts: Iterable[Account],
                  rows: Iterable[Participation]) -> Record:
    exclusive = {a.local_id for a in accounts if a.player_ids == (player.local_id,)}
    games = {}
    for row in rows:
        if row.player_id is not None:
            if row.player_id == player.local_id:
                games[row.match_id] = row.won
        elif row.account_id in exclusive and row.account_id in player.account_ids:
            games.setdefault(row.match_id, row.won)
    return Record(len(games), sum(games.values()))

