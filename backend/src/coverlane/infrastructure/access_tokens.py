"""Checks the access tokens that Supabase Auth gives to signed-in users (ADR 14)."""

from dataclasses import dataclass
from threading import Lock
from time import monotonic
from uuid import UUID

import jwt

_KEYS_TIMEOUT_SECONDS = 5
_KEYS_LIFETIME_SECONDS = 300
_SECONDS_BETWEEN_LOADS = 5
# The clocks of two servers are never exactly the same.
_CLOCK_DIFFERENCE_SECONDS = 10


class InvalidTokenError(Exception):
    """The token does not name a signed-in user. Never says why, and never holds the token."""


class KeysUnavailableError(Exception):
    """Supabase's public keys could not be loaded, so no token can be checked."""


@dataclass(frozen=True)
class TokenUser:
    id: UUID
    # Opened the demo without an account (ADR 19).
    is_guest: bool


class _SigningKeys:
    """Supabase's public keys, kept in memory.

    PyJWT's own cache makes valid tokens wait for forged ones while Supabase is failing.
    """

    def __init__(self, url: str) -> None:
        self._client = jwt.PyJWKClient(url, cache_jwk_set=False, timeout=_KEYS_TIMEOUT_SECONDS)
        self._lock = Lock()
        self._keys: dict[str | None, jwt.PyJWK] = {}
        self._expires_at = 0.0
        self._next_load_at = 0.0
        self._last_load_failed = False

    def find(self, key_id: str | None) -> jwt.PyJWK:
        # Known keys never wait for the lock.
        if key := self._known(key_id):
            return key
        with self._lock:
            # Anyone can send unknown key IDs, so they must not cause a request each.
            if not self._known(key_id) and monotonic() >= self._next_load_at:
                self._load()
        if key := self._known(key_id):
            return key
        if self._last_load_failed:
            raise KeysUnavailableError
        raise InvalidTokenError

    def _known(self, key_id: str | None) -> jwt.PyJWK | None:
        return self._keys.get(key_id) if monotonic() < self._expires_at else None

    def _load(self) -> None:
        try:
            self._keys = {key.key_id: key for key in self._client.get_signing_keys()}
            self._expires_at = monotonic() + _KEYS_LIFETIME_SECONDS
            self._last_load_failed = False
        except (jwt.PyJWTError, ValueError):
            self._last_load_failed = True
        finally:
            self._next_load_at = monotonic() + _SECONDS_BETWEEN_LOADS


class AccessTokens:
    def __init__(self, supabase_url: str) -> None:
        self._issuer = f"{supabase_url}/auth/v1"
        self._keys = _SigningKeys(f"{self._issuer}/.well-known/jwks.json")

    def user(self, token: str) -> TokenUser:
        """Return the user the token names, or raise one of the errors above."""
        try:
            claims = jwt.decode(
                token,
                self._keys.find(jwt.get_unverified_header(token).get("kid")),
                # Fixed here, because the token's own header is the caller's choice.
                algorithms=["ES256"],
                issuer=self._issuer,
                audience="authenticated",
                leeway=_CLOCK_DIFFERENCE_SECONDS,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
            return TokenUser(UUID(claims["sub"]), is_guest=claims.get("is_anonymous") is True)
        except (jwt.InvalidTokenError, ValueError):
            raise InvalidTokenError from None
