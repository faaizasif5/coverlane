"""Checks the access tokens that Supabase Auth gives to signed-in users (ADR 14)."""

from uuid import UUID

import jwt

_KEYS_TIMEOUT_SECONDS = 5
# The clocks of two servers are never exactly the same.
_CLOCK_DIFFERENCE_SECONDS = 10


class InvalidTokenError(Exception):
    """The token does not name a signed-in user. Never says why, and never holds the token."""


class KeysUnavailableError(Exception):
    """Supabase's public keys could not be loaded, so no token can be checked."""


class AccessTokens:
    def __init__(self, supabase_url: str) -> None:
        self._issuer = f"{supabase_url}/auth/v1"
        # Keeps the keys for five minutes. A token with an unknown key loads them again, but at
        # most every 30 seconds, so forged tokens cannot flood Supabase with requests.
        self._keys = jwt.PyJWKClient(
            f"{self._issuer}/.well-known/jwks.json", timeout=_KEYS_TIMEOUT_SECONDS
        )

    def user_id(self, token: str) -> UUID:
        """Return the user the token names, or raise one of the errors above."""
        key = self._signing_key(token)
        try:
            claims = jwt.decode(
                token,
                key,
                # Fixed here, because the token's own header is the caller's choice.
                algorithms=["ES256"],
                issuer=self._issuer,
                audience="authenticated",
                leeway=_CLOCK_DIFFERENCE_SECONDS,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
            return UUID(claims["sub"])
        except (jwt.InvalidTokenError, ValueError):
            raise InvalidTokenError from None

    def _signing_key(self, token: str) -> jwt.PyJWK:
        try:
            # Loaded first, so a problem with the keys is not mistaken for a bad token.
            self._keys.get_signing_keys()
        except (jwt.PyJWTError, ValueError):
            raise KeysUnavailableError from None
        try:
            return self._keys.get_signing_key_from_jwt(token)
        except jwt.PyJWKClientConnectionError:
            raise KeysUnavailableError from None
        except (jwt.PyJWTError, ValueError):
            raise InvalidTokenError from None
