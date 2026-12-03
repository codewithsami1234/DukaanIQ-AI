from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password, token_provider, verify_password
from app.models.entities import Shop, User
from app.schemas.dto import LoginIn, RegisterIn, ShopUpdate


def register_shop(db: Session, payload: RegisterIn) -> tuple[User, Shop]:
    email = payload.email.lower()
    user = User(email=email, password_hash=hash_password(payload.password))
    try:
        db.add(user)
        db.flush()
        shop = Shop(
            user_id=user.id,
            name=payload.shop_name.strip(),
            owner_name=payload.owner_name.strip(),
            phone=payload.phone,
            category=payload.category.strip(),
            currency=payload.currency,
        )
        db.add(shop)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError("An account with this email already exists.", 409) from exc
    db.refresh(user)
    db.refresh(shop)
    return user, shop


def login(db: Session, payload: LoginIn) -> tuple[User, Shop, str]:
    user = db.query(User).filter(User.email == payload.email.lower()).one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError("Incorrect email or password.", 401)
    if user.shop is None:
        raise AppError("Shop not found.", 404)
    token = token_provider.issue(db, user.id)
    db.commit()
    return user, user.shop, token


def update_shop(db: Session, shop: Shop, payload: ShopUpdate) -> Shop:
    shop.name = payload.name.strip()
    shop.owner_name = payload.owner_name.strip()
    shop.phone = payload.phone
    shop.category = payload.category.strip()
    db.commit()
    db.refresh(shop)
    return shop
