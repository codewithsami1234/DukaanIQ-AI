import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import get_settings, jwt_secret
from app.core.errors import AppError

_ITERATIONS = 260_000
_ALGORITHM = "HS256"


class LocalJwtProvider:
    """Local JWT issuer. A hosted identity provider can replace this module later."""

    name = "local-jwt"

    def issue(self, user_id: int) -> str:
        settings = get_settings()
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
        payload = {"sub": str(user_id), "exp": expire}
        token = jwt.encode(payload, jwt_secret(), algorithm=_ALGORITHM)
        if isinstance(token, bytes):
            return token.decode("utf-8")
        return token

    def read_user_id(self, token: str) -> int:
        try:
            payload = jwt.decode(token, jwt_secret(), algorithms=[_ALGORITHM])
            return int(payload["sub"])
        except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
            raise AppError("Not authenticated.", 401) from exc


token_provider = LocalJwtProvider()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations_text, salt_hex, digest_hex = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False
    candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(candidate, expected)
