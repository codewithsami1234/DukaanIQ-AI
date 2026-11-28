from fastapi import APIRouter

from app.api.routes import ai, auth, credits, customers, dashboard, health, products, reports, transactions

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(transactions.router)
api_router.include_router(products.router)
api_router.include_router(customers.router)
api_router.include_router(credits.router)
api_router.include_router(reports.router)
api_router.include_router(ai.router)
