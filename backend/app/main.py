from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.routers import (
    admin_catalog,
    admin_inventory,
    admin_orders,
    admin_whatsapp,
    auth,
    catering,
    public_orders,
    webhooks,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_production_security()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(public_orders.router)
app.include_router(admin_orders.router)
app.include_router(admin_inventory.router)
app.include_router(admin_catalog.router)
app.include_router(catering.router)
app.include_router(webhooks.router)
app.include_router(admin_whatsapp.router)

if settings.STORAGE_BACKEND == "local":
    uploads_path = Path(settings.LOCAL_UPLOAD_DIR).resolve()
    uploads_path.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(uploads_path)), name="uploads")


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "env": settings.ENV}


@app.get("/health/db", tags=["system"])
def health_db_check(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}
