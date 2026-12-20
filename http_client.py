"""Direct JSON requests with no proxy or redirect handling."""
from http.client import HTTPConnection, HTTPSConnection
import json
import ssl
from urllib.parse import urlsplit


class HttpError(Exception):
    def __init__(self, status: int):
        self.status = status
        super().__init__(f"HTTP {status}")


class HttpClient:
    def __init__(self, origin: str, *, timeout: float = 8,
                 context: ssl.SSLContext | None = None):
        url = urlsplit(origin)
        if (url.scheme not in ("http", "https") or not url.hostname
                or url.username is not None or url.path not in ("", "/")
                or url.query or url.fragment):
            raise ValueError("Expected an HTTP(S) origin")
        self.origin = url
        self.timeout = timeout
        self.context = context

    def request(self, method: str, path: str, *, headers=None, data=None, binary=False):
        if not path.startswith("/") or path.startswith("//") or "#" in path:
            raise ValueError("Expected an absolute path on this origin")
        options = {"Accept": "application/json", **(headers or {})}
        body = None
        if data is not None:
            options.setdefault("Content-Type", "application/json")
            body = json.dumps(data, allow_nan=False).encode()
        url = self.origin
        if url.scheme == "https":
            conn = HTTPSConnection(url.hostname, url.port, timeout=self.timeout,
                                   context=self.context)
        else:
            conn = HTTPConnection(url.hostname, url.port, timeout=self.timeout)
        try:
            conn.request(method, path, body=body, headers=options)
            response = conn.getresponse()
            if not 200 <= response.status < 300:
                raise HttpError(response.status)
            payload = response.read()
            if binary:
                return payload
            return json.loads(payload) if payload else None
        finally:
            conn.close()

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, data=None, **kwargs):
        return self.request("POST", path, data=data, **kwargs)
