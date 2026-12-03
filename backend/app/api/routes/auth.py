from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from app.api.deps import bearer_scheme, get_current_shop, get_current_user
from app.api.presenters import shop_out, user_out
from app.core.errors import AppError
from app.core.rate_limit import enforce_login, enforce_register, record_login_failure
from app.core.security import token_provider
from app.db.session import get_db
from app.models.entities import Shop, User
from app.schemas.dto import LoginIn, RegisterIn, ShopUpdate
from app.services.identity import login, register_shop, update_shop

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)) -> dict:
    enforce_register(request)
    user, shop = register_shop(db, payload)
    return {"user": user_out(user), "shop": shop_out(shop)}


@router.post("/login")
def login_route(payload: LoginIn, request: Request, db: Session = Depends(get_db)) -> dict:
    enforce_login(request, payload.email)
    try:
        user, shop, token = login(db, payload)
    except AppError as exc:
        if exc.status_code == 401:
            record_login_failure(request, payload.email)
        raise
    return {"access_token": token, "token_type": "bearer", "user": user_out(user), "shop": shop_out(shop)}


@router.post("/logout", status_code=204)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> None:
    if credentials is None or not credentials.credentials:
        raise AppError("Not authenticated.", 401)
    token_provider.revoke(db, credentials.credentials)


@router.get("/me")
def me(user: User = Depends(get_current_user), shop: Shop = Depends(get_current_shop)) -> dict:
    return {"user": user_out(user), "shop": shop_out(shop)}


@router.patch("/shop")
def patch_shop(payload: ShopUpdate, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    updated = update_shop(db, shop, payload)
    return shop_out(updated)
