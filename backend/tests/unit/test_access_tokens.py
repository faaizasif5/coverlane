"""Only a token that Supabase Auth signed for a signed-in user names a user."""

import base64
import hmac
import json
import time
from collections.abc import Iterator
from threading import Thread
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from coverlane.infrastructure import access_tokens
from coverlane.infrastructure.access_tokens import (
    AccessTokens,
    InvalidTokenError,
    KeysUnavailableError,
    TokenUser,
)
from tests.auth_server import KEY_ID, AuthServer, auth_server

USER = uuid4()


def encoded(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@pytest.fixture
def auth() -> Iterator[AuthServer]:
    with auth_server() as server:
        yield server


@pytest.fixture
def tokens(auth: AuthServer) -> AccessTokens:
    return AccessTokens(auth.url)


def test_a_valid_token_names_its_user(auth: AuthServer, tokens: AccessTokens) -> None:
    assert tokens.user(auth.token(USER)) == TokenUser(USER, is_guest=False)


@pytest.mark.parametrize(
    ("claim", "is_guest"), [(True, True), (False, False), (None, False), ("true", False)]
)
def test_a_token_says_if_its_user_is_a_guest(
    auth: AuthServer, tokens: AccessTokens, claim: object, is_guest: bool
) -> None:
    assert tokens.user(auth.token(USER, is_anonymous=claim)) == TokenUser(USER, is_guest)


def test_the_keys_are_loaded_once_for_many_tokens(auth: AuthServer, tokens: AccessTokens) -> None:
    for _ in range(3):
        tokens.user(auth.token(USER))

    assert auth.key_requests == 1


def test_a_little_clock_difference_is_accepted(auth: AuthServer, tokens: AccessTokens) -> None:
    now = int(time.time())

    assert tokens.user(auth.token(USER, iat=now + 5)) == TokenUser(USER, is_guest=False)


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"exp": int(time.time()) - 60}, id="expired"),
        pytest.param({"iss": "https://other.example/auth/v1"}, id="another issuer"),
        pytest.param({"aud": "anon"}, id="another audience"),
        pytest.param({"sub": "not-a-user"}, id="user ID of another form"),
        *[pytest.param({name: None}, id=f"no {name}") for name in ("exp", "iss", "aud", "sub")],
    ],
)
def test_wrong_or_missing_claims_are_refused(
    auth: AuthServer, tokens: AccessTokens, changes: dict[str, object]
) -> None:
    with pytest.raises(InvalidTokenError):
        tokens.user(auth.token(USER, **changes))


def test_a_token_signed_with_another_key_is_refused(auth: AuthServer, tokens: AccessTokens) -> None:
    forged = jwt.encode(
        auth.claims(USER),
        ec.generate_private_key(ec.SECP256R1()),
        algorithm="ES256",
        headers={"kid": KEY_ID},
    )

    with pytest.raises(InvalidTokenError):
        tokens.user(forged)


def test_an_unknown_key_is_refused(auth: AuthServer, tokens: AccessTokens) -> None:
    token = jwt.encode(
        auth.claims(USER), auth.private_key, algorithm="ES256", headers={"kid": "other"}
    )

    with pytest.raises(InvalidTokenError):
        tokens.user(token)


class Clock:
    now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(access_tokens, "monotonic", clock)
    return clock


@pytest.mark.usefixtures("clock")
def test_tokens_with_unknown_keys_cannot_flood_supabase(
    auth: AuthServer, tokens: AccessTokens
) -> None:
    for _ in range(5):
        with pytest.raises(InvalidTokenError):
            tokens.user(auth.token(USER, key_id="other"))

    assert auth.key_requests == 1


def test_an_outage_neither_floods_supabase_nor_affects_known_keys(
    auth: AuthServer, tokens: AccessTokens, clock: Clock
) -> None:
    tokens.user(auth.token(USER))
    auth.status = 500
    clock.now += 60

    for _ in range(5):
        with pytest.raises(KeysUnavailableError):
            tokens.user(auth.token(USER, key_id="other"))

    assert auth.key_requests == 2
    assert tokens.user(auth.token(USER)) == TokenUser(USER, is_guest=False)


def test_known_keys_do_not_wait_while_the_keys_are_loading(
    auth: AuthServer, tokens: AccessTokens, clock: Clock
) -> None:
    tokens.user(auth.token(USER))
    clock.now += 60
    auth.answers.clear()

    def forged() -> None:
        with pytest.raises(InvalidTokenError):
            tokens.user(auth.token(USER, key_id="other"))

    waiting = Thread(target=forged)
    waiting.start()
    while auth.key_requests < 2:
        time.sleep(0.01)

    assert tokens.user(auth.token(USER)) == TokenUser(USER, is_guest=False)
    assert waiting.is_alive(), "the keys must still be loading"
    auth.answers.set()
    waiting.join()


def test_a_new_key_is_found_and_an_old_one_expires(
    auth: AuthServer, tokens: AccessTokens, clock: Clock
) -> None:
    tokens.user(auth.token(USER))
    auth.body = auth.public_keys("new")

    clock.now += 60
    assert tokens.user(auth.token(USER, key_id="new")) == TokenUser(USER, is_guest=False)
    with pytest.raises(InvalidTokenError):
        tokens.user(auth.token(USER))


def test_keys_are_not_used_after_five_minutes(
    auth: AuthServer, tokens: AccessTokens, clock: Clock
) -> None:
    tokens.user(auth.token(USER))
    auth.status = 500
    clock.now += 301

    with pytest.raises(KeysUnavailableError):
        tokens.user(auth.token(USER))

    auth.status = 200
    clock.now += 5
    assert tokens.user(auth.token(USER)) == TokenUser(USER, is_guest=False)


def test_a_token_without_a_signature_is_refused(auth: AuthServer, tokens: AccessTokens) -> None:
    token = jwt.encode(auth.claims(USER), "", algorithm="none", headers={"kid": KEY_ID})

    with pytest.raises(InvalidTokenError):
        tokens.user(token)


def test_the_public_key_cannot_be_used_as_a_shared_secret(
    auth: AuthServer, tokens: AccessTokens
) -> None:
    """The classic attack: anyone can read the public key and sign with it."""
    public_key = auth.private_key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    # Signed by hand, because the library refuses to do it.
    header = {"alg": "HS256", "typ": "JWT", "kid": KEY_ID}
    parts = [encoded(json.dumps(part).encode()) for part in (header, auth.claims(USER))]
    signature = hmac.digest(public_key, ".".join(parts).encode(), "sha256")
    token = ".".join([*parts, encoded(signature)])

    with pytest.raises(InvalidTokenError):
        tokens.user(token)


@pytest.mark.parametrize("token", ["", "abc", "a.b.c", "é.é.é"])
def test_text_that_is_no_token_is_refused(tokens: AccessTokens, token: str) -> None:
    with pytest.raises(InvalidTokenError):
        tokens.user(token)


@pytest.mark.parametrize(
    ("status", "body"),
    [(500, "{}"), (200, "<html>"), (200, "[]"), (200, "{}"), (200, '{"keys": []}')],
)
def test_unusable_keys_are_not_the_tokens_fault(
    auth: AuthServer, tokens: AccessTokens, status: int, body: str
) -> None:
    auth.status, auth.body = status, body

    with pytest.raises(KeysUnavailableError):
        tokens.user(auth.token(USER))


def test_an_unreachable_server_is_not_the_tokens_fault(auth: AuthServer) -> None:
    with pytest.raises(KeysUnavailableError):
        AccessTokens("http://127.0.0.1:9").user(auth.token(USER))


def test_errors_never_hold_the_token(auth: AuthServer, tokens: AccessTokens) -> None:
    token = auth.token(USER, aud="anon")

    with pytest.raises(InvalidTokenError) as error:
        tokens.user(token)

    assert str(error.value) == ""
    assert error.value.__suppress_context__
