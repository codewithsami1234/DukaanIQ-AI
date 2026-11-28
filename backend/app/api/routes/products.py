from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_shop
from app.api.presenters import movement_out, product_out
from app.db.session import get_db
from app.models.entities import Shop
from app.schemas.dto import ProductIn, ProductPatch
from app.services.catalog import create_product, delete_product, get_product, list_movements, list_products, update_product

router = APIRouter(prefix="/api/products", tags=["products"])


@router.post("", status_code=201)
def create(payload: ProductIn, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return product_out(create_product(db, shop, payload))


@router.get("")
def listing(
    q: str | None = None,
    low_stock: bool = False,
    shop: Shop = Depends(get_current_shop),
    db: Session = Depends(get_db),
) -> dict:
    products = list_products(db, shop.id, q, low_stock)
    return {"items": [product_out(product) for product in products], "total": len(products)}


@router.get("/{product_id}")
def detail(product_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return product_out(get_product(db, shop.id, product_id))


@router.patch("/{product_id}")
def patch(product_id: int, payload: ProductPatch, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    return product_out(update_product(db, shop, product_id, payload))


@router.delete("/{product_id}")
def remove(product_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    delete_product(db, shop.id, product_id)
    return {"deleted": True}


@router.get("/{product_id}/movements")
def movements(product_id: int, shop: Shop = Depends(get_current_shop), db: Session = Depends(get_db)) -> dict:
    rows = list_movements(db, shop.id, product_id)
    return {"items": [movement_out(row) for row in rows]}
