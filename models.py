"""Detached account and player views."""
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Account:
    local_id: int
    raw: dict = field(repr=False)
    player_ids: tuple[int, ...] = ()

    @property
    def puuid(self) -> str:
        return self.raw["puuid"]

    @property
    def username(self) -> str:
        return self.raw.get("gameName") or self.raw.get("displayName") or ""

    @property
    def tag_line(self) -> str:
        return self.raw.get("tagLine") or ""

    @property
    def profile_icon_id(self) -> int | None:
        return self.raw.get("profileIconId")

    @property
    def level(self) -> int | None:
        return self.raw.get("summonerLevel")

    @property
    def level_progress_percent(self) -> int | float | None:
        return self.raw.get("percentCompleteForNextLevel")

    @property
    def xp_since_last_level(self) -> int | None:
        return self.raw.get("xpSinceLastLevel")

    @property
    def xp_until_next_level(self) -> int | None:
        return self.raw.get("xpUntilNextLevel")


@dataclass(frozen=True, slots=True)
class Player:
    local_id: int
    name: str | None
    account_ids: tuple[int, ...]
    gender: str | None = None
    discord_id: str | None = None


def normalize_profile(name, gender, discord_id):
    values = tuple((value or "").strip() or None for value in (name, gender, discord_id))
    dc = values[2]
    if dc and not (dc.isascii() and dc.isdecimal()):
        raise ValueError("Discord ID must contain digits only.")
    return values
