"""Stands in for Supabase Storage. Its answers were copied from the real one."""

import json
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Event, Thread

SECRET_KEY = "sb_secret_test"  # noqa: S105 - only this server accepts it
_BUCKET = "/storage/v1/object/certificates/"


class StorageServer:
    def __init__(self, url: str) -> None:
        self.url = url
        self.files: dict[str, bytes] = {}
        # Operations that fail with a server error.
        self.broken: set[str] = set()
        # Clear it to let requests hang.
        self.answers = Event()
        self.answers.set()


@contextmanager
def storage_server() -> Generator[StorageServer]:
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            data = self.rfile.read(int(self.headers["Content-Length"]))
            if path := self._path():
                if self.headers["Content-Type"] != "application/pdf":
                    self._refuse("InvalidMimeType")
                elif path in storage.files:
                    self._refuse("KeyAlreadyExists")
                else:
                    storage.files[path] = data
                    self._answer(200, b"{}")

        def do_GET(self) -> None:
            if path := self._existing_path():
                self._answer(200, storage.files[path])

        def do_DELETE(self) -> None:
            if path := self._existing_path():
                del storage.files[path]
                self._answer(200, b"{}")

        def _existing_path(self) -> str | None:
            path = self._path()
            if path is None or path in storage.files:
                return path
            self._refuse("NoSuchKey")
            return None

        def _path(self) -> str | None:
            storage.answers.wait(timeout=10)
            if self.command in storage.broken:
                self._answer(500, b"<html>Something broke</html>")
            elif self.headers["apikey"] != SECRET_KEY or not self.path.startswith(_BUCKET):
                self._refuse("NoSuchBucket")
            else:
                return self.path.removeprefix(_BUCKET)
            return None

        def _refuse(self, code: str) -> None:
            self._answer(400, json.dumps({"statusCode": "404", "code": code}).encode())

        def _answer(self, status: int, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.daemon_threads = True
        storage = StorageServer(f"http://127.0.0.1:{server.server_port}")
        Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
        yield storage
        storage.answers.set()
        server.shutdown()
