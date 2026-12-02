
import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.router import router as api_v1_router
from app.core.bootstrap import ensure_initial_admin, initialize_roles
from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.modules.advertising.service import expire_advertisements
from app.modules.routes.geographic_service import ensure_geographic_catalog
from app.modules.vehicle_catalog.service import (
    ensure_vehicle_catalog,
    normalize_bodywork_brand_names,
)


# Muestra en consola los mensajes de la aplicación (por ejemplo, los correos
# que no se envían cuando EMAIL_ENABLED=false). Uvicorn configura solo sus
# propios registros, así que sin esto los mensajes INFO no aparecerían.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:     %(name)s - %(message)s")

_ADVERTISEMENT_EXPIRATION_INTERVAL_SECONDS = 60


def _expire_due_advertisements(session_factory: Callable[[], Session]) -> None:
    with session_factory() as db:
        expire_advertisements(db)


async def _advertisement_expiration_loop(
    session_factory: Callable[[], Session],
) -> None:
    while True:
        await asyncio.sleep(_ADVERTISEMENT_EXPIRATION_INTERVAL_SECONDS)
        try:
            await asyncio.to_thread(_expire_due_advertisements, session_factory)
        except SQLAlchemyError:
            logging.getLogger(__name__).exception(
                "No se pudieron actualizar las publicidades vencidas."
            )


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    initialize_database = getattr(application.state, "initialize_database_on_startup", True)
    if initialize_database:
        init_db()
    session_factory = getattr(application.state, "session_factory", SessionLocal)
    with session_factory() as db:
        initialize_roles(db)
        if initialize_database:
            ensure_geographic_catalog(db)
            # Primero se limpian los nombres guardados para que la carga del
            # catálogo no cree duplicados con los nombres nuevos (issue #105).
            normalize_bodywork_brand_names(db)
            ensure_vehicle_catalog(db)
        ensure_initial_admin(db)
    expiration_task = asyncio.create_task(
        _advertisement_expiration_loop(session_factory)
    )
    try:
        yield
    finally:
        expiration_task.cancel()
        try:
            await expiration_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=settings.app_name,
    version="1.0.0-alpha.1",
    lifespan=lifespan,
)

app.include_router(api_v1_router)
