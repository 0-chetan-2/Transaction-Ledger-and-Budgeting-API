from fastapi import FastAPI
from app.routers.auth import router as auth_router
from app.routers.budgets import router as budget_router
from app.routers.transactions import router as Transaction_router
from app.models import User, Transaction, Budget
from app.routers import analytics

app=FastAPI()

app.include_router(auth_router)
app.include_router(Transaction_router)
app.include_router(budget_router)
app.include_router(analytics.router)