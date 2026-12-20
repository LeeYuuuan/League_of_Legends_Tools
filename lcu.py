"""League Client API adapter. Session credentials stay on loopback."""
from base64 import b64encode
import os
from pathlib import Path
import ssl

from http_client import HttpClient


class LcuClient:
    def __init__(self, lockfile: str | Path | None = None):
        path = lockfile or os.getenv("LCU_LOCKFILE")
        if not path:
            raise ValueError("Pass the lockfile path or set LCU_LOCKFILE")
        self.lockfile = Path(path)

    def get(self, path: str, *, binary=False):
        parts = self.lockfile.read_text(encoding="utf-8").strip().split(":")
        if (len(parts) != 5 or parts[4] != "https" or not parts[3]
                or not parts[2].isascii() or not parts[2].isdigit()
                or len(parts[2]) > 5 or not 1 <= int(parts[2]) <= 65535):
            raise ValueError("Invalid LCU lockfile")
        token = b64encode(f"riot:{parts[3]}".encode()).decode()
        # LCU uses a local certificate. Limit this exception to loopback.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        client = HttpClient(f"https://127.0.0.1:{int(parts[2])}", context=context)
        headers = {"Authorization": f"Basic {token}"}
        if binary:
            headers["Accept"] = "*/*"
        return client.get(path, headers=headers, binary=binary)

    def profile_icon(self, icon_id: int) -> bytes:
        if type(icon_id) is not int or icon_id < 0:
            raise ValueError("Invalid icon ID")
        return self.get(f"/lol-game-data/assets/v1/profile-icons/{icon_id}.jpg", binary=True)

    def current_account(self) -> dict:
        raw = self.get("/lol-summoner/v1/current-summoner")
        if not isinstance(raw, dict) or not raw.get("puuid"):
            raise ValueError("No current summoner available")
        return raw

