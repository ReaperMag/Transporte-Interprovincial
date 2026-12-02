"""Coordenadas aproximadas (centro de cabecera cantonal) de los cantones del catálogo.

Los datos provienen de Wikidata (propiedad P625). Las parroquias no tienen
coordenadas propias: usan las de su cantón. Sirven para dibujar esquemas de
ruta, no para navegación.
"""

import json
import unicodedata
from pathlib import Path
from typing import Final


def _normalize(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.strip().lower())
    return "".join(char for char in decomposed if unicodedata.category(char) != "Mn")


_DATA = json.loads(
    Path(__file__).with_name("ecuador_coordinates.json").read_text(encoding="utf-8")
)

_COORDINATES: Final[dict[tuple[str, str], tuple[float, float]]] = {
    (_normalize(province), _normalize(canton)): (latitude, longitude)
    for province, cantons in _DATA.items()
    for canton, (latitude, longitude) in cantons.items()
}


def find_coordinates(
    name: str, province: str, canton: str | None = None
) -> tuple[float, float] | None:
    """Devuelve (latitud, longitud) del cantón de la ciudad, o None si no se conoce."""
    canton_name = canton or name
    return _COORDINATES.get((_normalize(province), _normalize(canton_name)))
