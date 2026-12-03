from app.api.v1.endpoints import (
    audit,
    auth,
    customers,
    dashboard,
    health,
    intents,
    products,
    reports,
    transactions,
    workflows,
)
from fastapi import APIRouter

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(transactions.router)
api_router.include_router(customers.router)
api_router.include_router(products.router)
api_router.include_router(reports.router)
api_router.include_router(intents.router)
api_router.include_router(workflows.router)
api_router.include_router(audit.router)
