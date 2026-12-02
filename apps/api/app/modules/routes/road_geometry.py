"""Trazo por carretera entre dos puntos, consultado a un servicio de rutas tipo OSRM.

Cada tramo se guarda en la base de datos, así que se consulta una sola vez y se
reutiliza en todas las rutas que pasen por él. Si el servicio no responde, el
tramo queda sin trazo y quien lo use dibuja una línea recta.
"""

import json
import logging
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.routes.models import RouteSegmentGeometry

logger = logging.getLogger(__name__)

Coordinate = tuple[float, float]  # (latitud, longitud)
Path = list[Coordinate]

_MAX_PARALLEL_REQUESTS = 4


def segment_key(start: Coordinate, end: Coordinate) -> str:
    return f"{start[0]:.4f},{start[1]:.4f};{end[0]:.4f},{end[1]:.4f}"


def fetch_road_path(start: Coordinate, end: Coordinate) -> Path | None:
    """Pide el trazo por carretera al servicio de rutas; None si no se pudo obtener."""
    base_url = (settings.road_routing_url or "").rstrip("/")
    if not base_url:
        return None
    url = (
        f"{base_url}/route/v1/driving/"
        f"{start[1]:.5f},{start[0]:.5f};{end[1]:.5f},{end[0]:.5f}"
        "?overview=simplified&geometries=geojson"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "transporte-interprovincial"})
    try:
        with urllib.request.urlopen(  # noqa: S310 - URL configurada por el administrador
            request, timeout=settings.road_routing_timeout_seconds
        ) as response:
            data = json.load(response)
        coordinates = data["routes"][0]["geometry"]["coordinates"]
        path = [(round(lat, 5), round(lng, 5)) for lng, lat in coordinates]
    except Exception:  # noqa: BLE001 - cualquier fallo del servicio cae a línea recta
        logger.warning("No se pudo obtener el trazo por carretera", exc_info=True)
        return None
    return path if len(path) >= 2 else None


def get_road_paths(db: Session, pairs: list[tuple[Coordinate, Coordinate]]) -> list[Path | None]:
    """Devuelve el trazo por carretera de cada par (inicio, fin), o None si no hay."""
    keys = [segment_key(start, end) for start, end in pairs]
    stored = {
        row.key: [tuple(point) for point in json.loads(row.path)]
        for row in db.scalars(
            select(RouteSegmentGeometry).where(RouteSegmentGeometry.key.in_(keys))
        )
    }

    missing = {key: pair for key, pair in zip(keys, pairs) if key not in stored}
    if missing:
        with ThreadPoolExecutor(max_workers=_MAX_PARALLEL_REQUESTS) as pool:
            fetched = dict(zip(missing, pool.map(lambda pair: fetch_road_path(*pair), missing.values())))
        for key, path in fetched.items():
            if path is None:
                continue
            stored[key] = path
            try:
                with db.begin_nested():
                    db.add(RouteSegmentGeometry(key=key, path=json.dumps(path)))
            except IntegrityError:
                pass  # otra petición lo guardó al mismo tiempo
        db.commit()

    return [stored.get(key) for key in keys]
