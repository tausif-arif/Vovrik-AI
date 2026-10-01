"""Password hashing.

Argon2id via argon2-cffi, using the library's own defaults rather than a
hand-tuned parameter set. Tuning has to be re-measured when hardware changes,
and Argon2's own defaults already track the reference machine. If we ever need
faster verification, the parameters live in exactly one place here.

Used for human passwords only. API key secrets use HMAC instead, because Argon2
verification on every widget request is a denial-of-service amplifier.
"""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """False on any mismatch, including a malformed stored hash.

    Never raises: a corrupt row must read as "wrong password", not a 500.
    """
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """True when our parameters have moved on and the hash should be upgraded.

    Checked at login so old hashes improve as users sign in, instead of needing
    a forced reset.
    """
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True
