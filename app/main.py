
from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import get_settings
from app.modules.inventory.router import router as inventory_router
from app.modules.catalog.router import router as catalog_router
from app.observability.logging import configure_logging

configure_logging()
settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG,
)

app.include_router(health_router)
app.include_router(inventory_router)
app.include_router(catalog_router)