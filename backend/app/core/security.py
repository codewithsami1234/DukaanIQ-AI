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

    def issue(self, db, user_id: int) -> str:
        from app.models.entities import AuthSession

        settings = get_settings()
        expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
        session_id = secrets.token_urlsafe(24)
        db.add(AuthSession(id=session_id, user_id=user_id, expires_at=expire))
        db.flush()
        payload = {"sub": str(user_id), "exp": expire, "jti": session_id}
        token = jwt.encode(payload, jwt_secret(), algorithm=_ALGORITHM)
        if isinstance(token, bytes):
            return token.decode("utf-8")
        return token

    def read_user_id(self, db, token: str) -> int:
        from app.models.entities import AuthSession

        try:
            payload = jwt.decode(token, jwt_secret(), algorithms=[_ALGORITHM])
            user_id = int(payload["sub"])
            session_id = payload.get("jti")
            if not isinstance(session_id, str) or not session_id:
                raise AppError("Not authenticated.", 401)
        except AppError:
            raise
        except (jwt.PyJWTError, KeyError, TypeError, ValueError) as exc:
            raise AppError("Not authenticated.", 401) from exc
        row = db.get(AuthSession, session_id)
        now = datetime.now(timezone.utc)
        if row is None or row.user_id != user_id or row.revoked_at is not None or _as_utc(row.expires_at) <= now:
            raise AppError("Not authenticated.", 401)
        return user_id

    def revoke(self, db, token: str) -> None:
        from app.models.entities import AuthSession

        try:
            payload = jwt.decode(token, jwt_secret(), algorithms=[_ALGORITHM])
            session_id = payload.get("jti")
        except (jwt.PyJWTError, TypeError, ValueError) as exc:
            raise AppError("Not authenticated.", 401) from exc
        if not isinstance(session_id, str) or not session_id:
            raise AppError("Not authenticated.", 401)
        row = db.get(AuthSession, session_id)
        if row is None or row.revoked_at is not None:
            raise AppError("Not authenticated.", 401)
        row.revoked_at = datetime.now(timezone.utc)
        db.commit()


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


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
