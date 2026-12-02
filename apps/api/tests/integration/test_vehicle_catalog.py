from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.buses.models import Bus, BusTemplate
from app.modules.cooperatives.models import Cooperative
from app.modules.vehicle_catalog.catalog_data import (
    BODYWORK_BRANDS,
    BODYWORK_LOCATIONS,
    BODYWORK_PROVINCE_CAPITALS,
    CHASSIS_BRANDS,
    CHASSIS_ORIGIN_COUNTRIES,
)
from app.modules.vehicle_catalog.models import BodyworkBrand
from app.modules.vehicle_catalog.service import (
    _normalize_name,
    ensure_vehicle_catalog,
    normalize_bodywork_brand_names,
)


CATALOG_URL = "/api/v1/admin/vehicle-catalog"
ADMIN_EMAIL = "bootstrap-admin@example.com"
ADMIN_PASSWORD = "TestBootstrapAdmin123!"


def seed_catalog(engine) -> None:
    with Session(engine) as db:
        ensure_vehicle_catalog(db)


def login_as_admin(client) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
        headers={"Origin": settings.frontend_origin},
    )
    assert response.status_code == 200


def test_admin_catalog_includes_preloaded_brands_and_geographic_metadata(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)

    response = client.get(CATALOG_URL)

    assert response.status_code == 200
    catalog = response.json()
    assert {item["name"] for item in catalog["chassis"]} >= set(CHASSIS_BRANDS)
    assert {item["name"] for item in catalog["bodyworks"]} >= set(BODYWORK_BRANDS)
    assert {
        item["name"]: item["originCountry"]
        for item in catalog["chassis"]
        if item["name"] in CHASSIS_ORIGIN_COUNTRIES
    } == CHASSIS_ORIGIN_COUNTRIES
    assert {
        item["name"]: item["location"]
        for item in catalog["bodyworks"]
        if item["name"] in BODYWORK_LOCATIONS
    } == BODYWORK_LOCATIONS
    assert set(catalog["bodyworkLocations"]) == set(BODYWORK_PROVINCE_CAPITALS.values())


def test_new_chassis_country_is_returned_as_catalogued_metadata(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)
    headers = {"Origin": settings.frontend_origin}

    create_response = client.post(
        f"{CATALOG_URL}/chassis",
        json={"name": "Marca de prueba", "originCountry": "País de prueba"},
        headers=headers,
    )

    assert create_response.status_code == 201
    assert create_response.json()["originCountry"] == "País de prueba"
    catalog_response = client.get(CATALOG_URL)
    assert catalog_response.status_code == 200
    assert any(
        item["name"] == "Marca de prueba" and item["originCountry"] == "País de prueba"
        for item in catalog_response.json()["chassis"]
    )


def test_admin_can_create_bodywork_at_a_provincial_capital(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)

    response = client.post(
        f"{CATALOG_URL}/bodyworks",
        json={"name": "Carrocería de prueba", "location": "Guaranda"},
        headers={"Origin": settings.frontend_origin},
    )

    assert response.status_code == 201
    assert response.json()["location"] == "Guaranda"


def test_preloaded_bodywork_brands_show_only_the_brand_name(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)

    names = [item["name"] for item in client.get(CATALOG_URL).json()["bodyworks"]]

    assert "Cepeda" in names
    assert not [name for name in names if name.casefold().startswith("carrocer")]


def create_bodywork(db, name: str, location: str | None = None) -> BodyworkBrand:
    brand = BodyworkBrand(name=name, normalized_name=_normalize_name(name), location=location)
    db.add(brand)
    db.flush()
    return brand


def create_bus(db, number: str, body_brand: str, bodywork_brand_id: int | None) -> Bus:
    cooperative = db.scalar(select(Cooperative))
    if cooperative is None:
        cooperative = Cooperative(name="Cooperativa Catálogo", ruc="1790000000001")
        db.add(cooperative)
        db.flush()
    template = db.scalar(select(BusTemplate))
    if template is None:
        template = BusTemplate(cooperative_id=cooperative.id, name="Plantilla", rows=1, columns=1)
        db.add(template)
        db.flush()
    bus = Bus(
        cooperative_id=cooperative.id,
        number=number,
        plate=f"PBA-{number.zfill(4)}",
        chassis_brand="Hino",
        body_brand=body_brand,
        bodywork_brand_id=bodywork_brand_id,
        template_id=template.id,
    )
    db.add(bus)
    db.flush()
    return bus


def test_migration_renames_bodywork_brands_and_keeps_their_buses(test_environment):
    _, engine = test_environment
    with Session(engine) as db:
        brand = create_bodywork(db, "Carrocerías Cepeda", "Ambato")
        linked_bus = create_bus(db, "1", "Carrocerías Cepeda", brand.id)
        legacy_bus = create_bus(db, "2", "Marcopolo", None)
        db.commit()
        brand_id, linked_id, legacy_id = brand.id, linked_bus.id, legacy_bus.id

        assert normalize_bodywork_brand_names(db) == 1

    with Session(engine) as db:
        brand = db.get(BodyworkBrand, brand_id)
        assert (brand.name, brand.normalized_name, brand.location) == ("Cepeda", "cepeda", "Ambato")
        linked_bus = db.get(Bus, linked_id)
        assert (linked_bus.bodywork_brand_id, linked_bus.body_brand) == (brand_id, "Cepeda")
        assert db.get(Bus, legacy_id).body_brand == "Marcopolo"


def test_migration_merges_into_an_existing_brand_with_the_clean_name(test_environment):
    _, engine = test_environment
    with Session(engine) as db:
        prefixed = create_bodywork(db, "CARROCERIAS Miral", "Ambato")
        clean = create_bodywork(db, "Miral")
        bus = create_bus(db, "3", "CARROCERIAS Miral", prefixed.id)
        db.commit()
        prefixed_id, clean_id, bus_id = prefixed.id, clean.id, bus.id

        assert normalize_bodywork_brand_names(db) == 1

    with Session(engine) as db:
        assert db.get(BodyworkBrand, prefixed_id) is None
        clean = db.get(BodyworkBrand, clean_id)
        assert (clean.name, clean.location) == ("Miral", "Ambato")
        bus = db.get(Bus, bus_id)
        assert (bus.bodywork_brand_id, bus.body_brand) == (clean_id, "Miral")
        assert db.scalar(select(func.count()).select_from(BodyworkBrand)) == 1


def test_migration_is_idempotent_and_ignores_the_singular_word(test_environment):
    _, engine = test_environment
    with Session(engine) as db:
        create_bodywork(db, "Carrocerías Varma")
        create_bodywork(db, "Carrocería de prueba")
        db.commit()

        assert normalize_bodywork_brand_names(db) == 1
        assert normalize_bodywork_brand_names(db) == 0
        names = set(db.scalars(select(BodyworkBrand.name)))

    assert names == {"Varma", "Carrocería de prueba"}


def test_migrating_before_loading_the_catalog_does_not_duplicate_brands(test_environment):
    _, engine = test_environment
    with Session(engine) as db:
        # Base anterior a la corrección: las marcas precargadas con el prefijo.
        for name in BODYWORK_BRANDS:
            create_bodywork(db, f"Carrocerías {name}", BODYWORK_LOCATIONS.get(name))
        db.commit()

        normalize_bodywork_brand_names(db)
        assert ensure_vehicle_catalog(db) == len(CHASSIS_BRANDS)
        names = list(db.scalars(select(BodyworkBrand.name)))

    assert sorted(names) == sorted(BODYWORK_BRANDS)


def test_api_strips_the_word_carrocerias_when_creating_or_editing_bodyworks(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)
    origin = {"Origin": settings.frontend_origin}

    created = client.post(
        f"{CATALOG_URL}/bodyworks",
        json={"name": "  CARROCERIAS   Nueva  Marca ", "location": "Guaranda"},
        headers=origin,
    )
    assert created.status_code == 201, created.text
    assert created.json()["name"] == "Nueva Marca"

    edited = client.patch(
        f"{CATALOG_URL}/bodyworks/{created.json()['id']}",
        json={"name": "Carrocerías Marca Editada", "location": "Guaranda"},
        headers=origin,
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["name"] == "Marca Editada"

    # Tras quitar el prefijo, «Cepeda» ya existe en el catálogo precargado.
    duplicate = client.post(
        f"{CATALOG_URL}/bodyworks",
        json={"name": "Carrocerías Cepeda", "location": "Ambato"},
        headers=origin,
    )
    assert duplicate.status_code == 409


def test_api_rejects_a_bodywork_named_only_carrocerias(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)

    response = client.post(
        f"{CATALOG_URL}/bodyworks",
        json={"name": "Carrocerías", "location": "Guaranda"},
        headers={"Origin": settings.frontend_origin},
    )

    assert response.status_code == 422
    assert "Carrocerías" in response.json()["detail"]


def test_api_keeps_the_word_in_chassis_brands(test_environment):
    client, engine = test_environment
    seed_catalog(engine)
    login_as_admin(client)

    response = client.post(
        f"{CATALOG_URL}/chassis",
        json={"name": "Carrocerías Chasis", "originCountry": "Ecuador"},
        headers={"Origin": settings.frontend_origin},
    )

    assert response.status_code == 201, response.text
    assert response.json()["name"] == "Carrocerías Chasis"
