"""Password hashing, cryptographic token generation, and CSRF verification."""

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_password_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except VerifyMismatchError:
        return False


def generate_token(nbytes: int = 32) -> str:
    """Generate a URL-safe random secret token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a raw token for safe server-side storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def verify_csrf_token(cookie_or_session_token: str, header_token: str | None) -> bool:
    """Constant-time comparison for CSRF validation."""
    if not cookie_or_session_token or not header_token:
        return False
    return hmac.compare_digest(cookie_or_session_token, header_token)

