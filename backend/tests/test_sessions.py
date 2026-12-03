from datetime import datetime, timedelta, timezone

import jwt

from app.core.security import jwt_secret
from app.db.session import SessionLocal
from app.models.entities import AuthSession
from tests.conftest import register


def test_login_logout_revocation_expiry_and_old_tokens(client):
    headers, _ = register(client, email="sessions@example.com")
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "sessions@example.com"

    logged_out = client.post("/api/auth/logout", headers=headers)
    assert logged_out.status_code == 204
    revoked = client.get("/api/auth/me", headers=headers)
    assert revoked.status_code == 401
    reused = client.get("/api/dashboard/summary", headers=headers)
    assert reused.status_code == 401

    fresh = client.post("/api/auth/login", json={"email": "sessions@example.com", "password": "password123"})
    assert fresh.status_code == 200, fresh.text
    token = fresh.json()["access_token"]
    current = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/auth/me", headers=current).status_code == 200

    db = SessionLocal()
    row = db.query(AuthSession).filter(AuthSession.revoked_at.is_(None)).one()
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    db.close()
    expired = client.get("/api/auth/me", headers=current)
    assert expired.status_code == 401

    stale = jwt.encode({"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(minutes=5)}, jwt_secret(), algorithm="HS256")
    old = client.get("/api/auth/me", headers={"Authorization": f"Bearer {stale}"})
    assert old.status_code == 401
    assert client.get("/api/auth/me", headers=headers).status_code == 401
