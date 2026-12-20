"""Loopback-only web UI for the session roster."""
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import webbrowser
import secrets
from champion_guide import render
from sqlite_store import default_path
import re

from icons import profile_icon

from lcu import LcuClient
from roster import sync_current_account
from sqlite_store import SQLiteRoster

ASSETS = Path(__file__).with_name("web")
FILES = {"/scout.svg": ("scout.svg", "image/svg+xml"),
         "/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css")}


class Session:
    def __init__(self, store, source):
        self.store = store
        self.source = source
        self.current = None

    def view(self, selected=None):
        revision = getattr(self.store, "revision", None)
        players, accounts = self.store.snapshot()
        return dict(selected=selected, current=self.current, revision=revision,
                    players=[asdict(p) for p in players],
                    accounts=[dict(id=a.local_id, name=a.username, tag=a.tag_line,
                                   icon=a.profile_icon_id, level=a.level, xp=a.level_progress_percent,
                                   players=a.player_ids) for a in accounts])

    def apply(self, action, data):
        s = self.store
        if action == "sync":
            self.current = None
            a = sync_current_account(self.source, s)
            self.current = a.local_id
            return self.view(a.player_ids[0])
        pid = data.get("player")
        if action == "profile":
            fields = {k: data.get(k, "") for k in ("name", "gender", "discord_id")}
            if not all(isinstance(v, str) and len(v) <= 80 for v in fields.values()):
                raise ValueError
            if pid is None:
                pid = s.create_player(**fields).local_id
            else:
                s.edit_player(pid, **fields)
        else:
            aid = data["account"]
            account = s.get(aid)
            if not account or not s.get_player(pid):
                raise ValueError
            if action == "unlink":
                s.unlink(pid, aid)
            elif action == "link":
                s.link(pid, aid)
            elif action == "transfer":
                s.transfer(pid, aid)
            else:
                raise ValueError
        return self.view(pid)


class Handler(BaseHTTPRequestHandler):
    def champions(self):
        try:
            _, page = render()
        except FileNotFoundError:
            return self.reply(b'<a href="/">Roster</a> | Run sync_champions.py first.', 503, "text/html")
        nonce = secrets.token_urlsafe(24)
        page = page.replace("<script>", f'<script nonce="{nonce}">', 1)
        page = page.replace("<style>", f'<link rel="icon" href="/scout.svg"><style nonce="{nonce}">'
                            'header{flex-wrap:wrap}header a{background:#e1f3eb;border-radius:12px;'
                            'text-decoration:none;color:#14664f;padding:9px 14px;font-weight:600}', 1)
        page = page.replace("<header>", '<header><a href="/">&#8592; Roster</a>', 1)
        return self.reply(page.encode(), mime="text/html", nonce=nonce)

    def log_message(self, *args):
        pass

    def reply(self, value, status=200, mime="application/json", nonce=None):
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "private, max-age=86400" if mime in ("image/jpeg", "image/png") else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        policy = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        if nonce:
            policy += f"; script-src 'nonce-{nonce}'; style-src 'nonce-{nonce}'"
        self.send_header("Content-Security-Policy", policy)
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        return self.headers.get("Host") == self.server.address

    def do_GET(self):
        if not self.allowed():
            return self.reply({}, 403)
        if self.path == "/champions":
            return self.champions()
        if re.fullmatch(r"/[0-9]+[.][0-9]+[.][0-9]+/(standard|classic)/[0-9]+-(portrait|[PQWER])[.]png", self.path):
            image = default_path().parent / "champions" / self.path[1:]
            if image.is_file():
                return self.reply(image.read_bytes(), mime="image/png")
            return self.reply({}, 404)
        match = re.fullmatch(r"/icons/([0-9]{1,8})[.]jpg", self.path)
        if match:
            data = profile_icon(self.server.session.source, int(match[1]))
            if data:
                return self.reply(data, mime="image/jpeg")
            return self.reply({}, 404)
        if self.path in FILES:
            filename, mime = FILES[self.path]
            return self.reply((ASSETS / filename).read_bytes(), mime=mime)
        if self.path == "/api/revision":
            return self.reply(getattr(self.server.session.store, "revision", None))
        if self.path == "/api/roster":
            return self.reply(self.server.session.view())
        self.reply({}, 404)

    def do_POST(self):
        if (not self.allowed() or self.headers.get("Origin") != "http://" + self.server.address
                or self.headers.get_content_type() != "application/json"):
            return self.reply({}, 403)
        if self.path not in ("/api/sync", "/api/profile", "/api/link", "/api/unlink", "/api/transfer"):
            return self.reply({}, 404)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 4096:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            result = self.server.session.apply(self.path[5:], data)
        except Exception:
            if self.path == "/api/sync":
                return self.reply({"error": "Sign in to League Client and check your lockfile."}, 503)
            return self.reply({"error": "Check the profile fields or refresh the roster."}, 400)
        self.reply(result)


class LocalServer(HTTPServer):
    allow_reuse_address = False

    def __init__(self, session, port=8766):
        super().__init__(("127.0.0.1", port), Handler)
        self.address = f"127.0.0.1:{self.server_port}"
        self.session = session

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(3)
        return connection, address


if __name__ == "__main__":
    source = LcuClient(os.getenv("LCU_LOCKFILE") or "D:/RIOT/Riot Games/League of Legends/lockfile")
    store = SQLiteRoster()
    with LocalServer(Session(store, source)) as server:
        url = "http://" + server.address
        print(url, flush=True)
        webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            store.close()

