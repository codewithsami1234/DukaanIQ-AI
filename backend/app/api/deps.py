from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import token_provider
from app.db.session import get_db
from app.models.entities import Shop, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AppError("Not authenticated.", 401)
    user_id = token_provider.read_user_id(db, credentials.credentials)
    user = db.get(User, user_id)
    if user is None:
        raise AppError("Not authenticated.", 401)
    return user


def get_current_shop(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Shop:
    shop = db.query(Shop).filter(Shop.user_id == user.id).one_or_none()
    if shop is None:
        raise AppError("Shop not found.", 404)
    return shop
