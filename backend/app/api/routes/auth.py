from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_shop, get_current_user
from app.api.presenters import shop_out, user_out
from app.db.session import get_db
from app.models.entities import Shop, User
from app.schemas.dto import LoginIn, RegisterIn, ShopUpdate
from app.services.identity import login, register_shop, update_shop

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> dict:
    user, shop = register_shop(db, payload)
    return {"user": user_out(user), "shop": shop_out(shop)}


@router.post("/login")
def login_route(payload: LoginIn, db: Session = Depends(get_db)) -> dict:
    user, shop, token = login(db, payload)
    return {"access_token": token, "token_type": "bearer", "user": user_out(user), "shop": shop_out(shop)}


@router.get("/me")
def me(user: User = Depends(get_current_user), shop: Shop = Depends(get_current_shop)) -> dict:
    return {"user": user_out(user), "shop": shop_out(shop)}


@router.patch("/shop")
def patch_shop(payload: ShopUpdate, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    updated = update_shop(db, shop, payload)
    return shop_out(updated)
