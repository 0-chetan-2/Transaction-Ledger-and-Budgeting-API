
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.session import engine
from app.routers.auth import router as auth_router
from app.routers.budgets import router as budget_router
from app.routers.transactions import router as transaction_router
from app.routers import analytics

from app.models import User, Transaction, Budget


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Application startup
    yield

    # Application shutdown
    await engine.dispose()


app = FastAPI(lifespan=lifespan)

app.include_router(auth_router)
app.include_router(transaction_router)
app.include_router(budget_router)
app.include_router(analytics.router)
