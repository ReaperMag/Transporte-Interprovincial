from unicodedata import combining, normalize

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.modules.buses.models import Bus
from app.modules.vehicle_catalog.catalog_data import (
    BODYWORK_BRANDS,
    BODYWORK_LOCATIONS,
    CHASSIS_BRANDS,
    CHASSIS_IMAGE_URLS,
    CHASSIS_ORIGIN_COUNTRIES,
)
from app.modules.vehicle_catalog.models import BodyworkBrand, ChassisBrand


class CatalogItemNotFoundError(Exception):
    pass


class DuplicateCatalogItemError(Exception):
    pass


class InvalidCatalogNameError(ValueError):
    """El nombre quedó vacío después de limpiarlo."""


def _normalize_name(value: str) -> str:
    decomposed = normalize("NFKD", value.casefold())
    return " ".join(
        "".join(character for character in decomposed if not combining(character)).split()
    )


# Palabra que antes se repetía al inicio de todas las marcas de carrocería (issue #105).
_BODYWORK_PREFIX = "carrocerias"


def strip_bodywork_prefix(name: str) -> str:
    """
    Quita la palabra «Carrocerías» del inicio del nombre de una marca de carrocería.

    Solo considera el plural, sin distinguir mayúsculas ni tildes, para no alterar
    nombres como «Carrocería de prueba». Devuelve una cadena vacía si el nombre era
    solo esa palabra.
    """
    words = name.split(maxsplit=1)
    if words and _normalize_name(words[0]) == _BODYWORK_PREFIX:
        return words[1].strip() if len(words) > 1 else ""
    return name.strip()


def normalize_bodywork_brand_names(db: Session) -> int:
    """
    Quita «Carrocerías» del nombre de las marcas de carrocería ya guardadas.

    Se ejecuta al iniciar, antes de cargar el catálogo, para que las marcas
    precargadas con el nombre limpio no se creen duplicadas. Si ya existe una marca
    con el nombre limpio, se le pasan los buses y se elimina la marca con el prefijo.
    El nombre histórico de los buses (body_brand) se actualiza cuando coincide
    exactamente con el nombre anterior. Es idempotente.
    """
    brands = list(db.scalars(select(BodyworkBrand)))
    by_normalized_name = {brand.normalized_name: brand for brand in brands}
    changed = 0

    for brand in brands:
        clean_name = strip_bodywork_prefix(brand.name)
        if not clean_name or clean_name == brand.name:
            continue

        previous_name = brand.name
        clean_normalized = _normalize_name(clean_name)
        existing = by_normalized_name.get(clean_normalized)

        if existing is not None and existing.id != brand.id:
            # Ya hay una marca con el nombre limpio: se conservan sus datos y se
            # completan los que le falten con los de la marca que se elimina.
            db.execute(
                update(Bus)
                .where(Bus.bodywork_brand_id == brand.id)
                .values(bodywork_brand_id=existing.id)
            )
            existing.location = existing.location or brand.location
            existing.image_url = existing.image_url or brand.image_url
            by_normalized_name.pop(brand.normalized_name, None)
            db.delete(brand)
            db.flush()
            final_name = existing.name
        else:
            by_normalized_name.pop(brand.normalized_name, None)
            brand.name = clean_name
            brand.normalized_name = clean_normalized
            by_normalized_name[clean_normalized] = brand
            final_name = clean_name

        db.execute(
            update(Bus).where(Bus.body_brand == previous_name).values(body_brand=final_name)
        )
        changed += 1

    if changed:
        db.commit()
    return changed


def _create_item(
    db: Session,
    model: type[ChassisBrand] | type[BodyworkBrand],
    name: str,
    image_url: str | None = None,
    origin_country: str | None = None,
    location: str | None = None,
):
    normalized_name = _normalize_name(name)
    existing = db.scalar(select(model).where(model.normalized_name == normalized_name))
    if existing is not None:
        raise DuplicateCatalogItemError
    item_data = {
        "name": name,
        "normalized_name": normalized_name,
        "image_url": image_url,
    }
    if model is ChassisBrand:
        item_data["origin_country"] = origin_country
    else:
        item_data["location"] = location
    item = model(**item_data)
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateCatalogItemError from exc
    return item


def _get_item(db: Session, model: type[ChassisBrand] | type[BodyworkBrand], item_id: int):
    item = db.get(model, item_id)
    if item is None:
        raise CatalogItemNotFoundError
    return item


def list_items(db: Session, model: type[ChassisBrand] | type[BodyworkBrand]):
    return db.scalars(select(model).order_by(func.lower(model.name), model.id)).all()


def _clean_item_name(model: type[ChassisBrand] | type[BodyworkBrand], name: str) -> str:
    """
    Une los espacios repetidos y, en las carrocerías, quita la palabra «Carrocerías»
    del inicio, porque la sección ya indica que son carrocerías (issue #105).
    """
    clean_name = " ".join(name.split())
    if model is BodyworkBrand:
        clean_name = strip_bodywork_prefix(clean_name)
        if not clean_name:
            raise InvalidCatalogNameError(
                "Escribe el nombre de la marca; no hace falta la palabra «Carrocerías»."
            )
    return clean_name


def create_item(
    db: Session,
    model: type[ChassisBrand] | type[BodyworkBrand],
    name: str,
    image_url: str | None = None,
    origin_country: str | None = None,
    location: str | None = None,
):
    return _create_item(
        db,
        model,
        _clean_item_name(model, name),
        image_url,
        origin_country,
        location,
    )


def update_item(
    db: Session,
    model: type[ChassisBrand] | type[BodyworkBrand],
    item_id: int,
    name: str,
    image_url: str | None = None,
    origin_country: str | None = None,
    location: str | None = None,
):
    item = _get_item(db, model, item_id)
    name = _clean_item_name(model, name)
    normalized_name = _normalize_name(name)
    duplicate = db.scalar(
        select(model).where(model.normalized_name == normalized_name, model.id != item_id)
    )
    if duplicate is not None:
        raise DuplicateCatalogItemError
    item.name = name
    item.normalized_name = normalized_name
    if model is ChassisBrand:
        item.image_url = image_url
        item.origin_country = origin_country
    if model is BodyworkBrand:
        item.location = location
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateCatalogItemError from exc
    return item


def delete_item(
    db: Session,
    model: type[ChassisBrand] | type[BodyworkBrand],
    item_id: int,
) -> None:
    item = _get_item(db, model, item_id)
    db.delete(item)
    db.commit()


def ensure_vehicle_catalog(db: Session) -> int:
    added = 0
    changed = False
    for model, names in ((ChassisBrand, CHASSIS_BRANDS), (BodyworkBrand, BODYWORK_BRANDS)):
        existing = {item.normalized_name: item for item in db.scalars(select(model))}
        for name in names:
            normalized_name = _normalize_name(name)
            if normalized_name in existing:
                if model is ChassisBrand and existing[normalized_name].image_url is None:
                    existing[normalized_name].image_url = CHASSIS_IMAGE_URLS.get(name)
                    changed = True
                if model is ChassisBrand and existing[normalized_name].origin_country is None:
                    existing[normalized_name].origin_country = CHASSIS_ORIGIN_COUNTRIES.get(name)
                    changed = True
                if model is BodyworkBrand and existing[normalized_name].location is None:
                    existing[normalized_name].location = BODYWORK_LOCATIONS.get(name)
                    changed = True
                continue
            item_data = {
                "name": name,
                "normalized_name": normalized_name,
                "image_url": CHASSIS_IMAGE_URLS.get(name),
            }
            if model is ChassisBrand:
                item_data["origin_country"] = CHASSIS_ORIGIN_COUNTRIES.get(name)
            else:
                item_data["location"] = BODYWORK_LOCATIONS.get(name)
            item = model(**item_data)
            db.add(item)
            existing[normalized_name] = item
            added += 1
    if added or changed:
        db.commit()
    return added
