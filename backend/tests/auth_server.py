"""Stands in for Supabase Auth: signs access tokens and serves the public keys."""

import json
import time
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Event, Thread
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from jwt.algorithms import ECAlgorithm

KEY_ID = "test-key"


class AuthServer:
    def __init__(self, url: str) -> None:
        self.url = url
        self.private_key = ec.generate_private_key(ec.SECP256R1())
        self.key_requests = 0
        # What it answers when asked for its keys.
        self.status = 200
        self.body = self.public_keys()
        # Clear it to let requests for the keys hang.
        self.answers = Event()
        self.answers.set()

    def public_keys(self, key_id: str = KEY_ID) -> str:
        key = ECAlgorithm.to_jwk(self.private_key.public_key(), as_dict=True)
        return json.dumps({"keys": [key | {"kid": key_id, "alg": "ES256", "use": "sig"}]})

    def claims(self, user_id: object, **changes: object) -> dict[str, Any]:
        """Return valid claims. A change to None removes one."""
        now = int(time.time())
        claims: dict[str, object] = {
            "iss": f"{self.url}/auth/v1",
            "aud": "authenticated",
            "sub": str(user_id),
            "iat": now,
            "exp": now + 3600,
            "email": "sam@example.com",
        }
        return {name: value for name, value in (claims | changes).items() if value is not None}

    def token(self, user_id: object, key_id: object = KEY_ID, **changes: object) -> str:
        return jwt.encode(
            self.claims(user_id, **changes),
            self.private_key,
            algorithm="ES256",
            headers={"kid": key_id},
        )


@contextmanager
def auth_server() -> Generator[AuthServer]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            found = self.path == "/auth/v1/.well-known/jwks.json"
            auth.key_requests += 1
            auth.answers.wait(timeout=10)
            self.send_response(auth.status if found else 404)
            self.end_headers()
            self.wfile.write(auth.body.encode())

        def do_POST(self) -> None:
            # Refusing before the body is read would sometimes reset the connection instead.
            self.rfile.read(int(self.headers["Content-Length"]))
            self.send_error(501)

        def log_message(self, format: str, *args: object) -> None:
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        auth = AuthServer(f"http://127.0.0.1:{server.server_port}")
        Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
        yield auth
        server.shutdown()
