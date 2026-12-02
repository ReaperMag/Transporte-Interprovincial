"""Crea datos de ejemplo para probar rutas con kilómetros en Tung Tung."""

import sys
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal, init_db
from app.core.security import hash_password
from app.modules.accounts.models import Account, AccountType
from app.modules.buses.models import (
    Bus,
    BusGroup,
    BusTemplate,
    BusOrigin,
    BusStatus,
    SeatType,
    TemplateSeat,
)
from app.modules.cooperatives.models import Cooperative
from app.modules.routes.models import City, Fare, Route, RouteStop, RouteType
from app.modules.schedules.models import Frequency
from app.modules.roles_permissions.seed import ensure_default_roles


COOPERATIVE_NAME = "Tung Tung"
COOPERATIVE_RUC = "1799999999001"
ADMIN_EMAIL = "tungtung@transporte.com"
PASSWORD = "TungTung123!"


def get_or_create(db: Session, model, **values):
    identity = next(iter(values.items()))
    existing = db.scalar(select(model).where(identity[1] == getattr(model, identity[0])))
    if existing is not None:
        for key, value in values.items():
            setattr(existing, key, value)
        return existing
    item = model(**values)
    db.add(item)
    db.flush()
    return item


def main() -> None:
    init_db()
    with SessionLocal() as db:
        cooperative = db.scalar(select(Cooperative).where(Cooperative.name == COOPERATIVE_NAME))
        if cooperative is None:
            cooperative = Cooperative(
                name=COOPERATIVE_NAME,
                ruc=COOPERATIVE_RUC,
                address="Ambato, Tungurahua",
                phone="0999999999",
                email=ADMIN_EMAIL,
            )
            db.add(cooperative)
            db.flush()

        roles = ensure_default_roles(db)
        admin_role = roles["cooperative_admin"]
        admin_account = db.scalar(select(Account).where(Account.email == ADMIN_EMAIL))
        if admin_account is None:
            admin_account = Account(
                email=ADMIN_EMAIL,
                password_hash=hash_password(PASSWORD),
                account_type=AccountType.COOPERATIVE,
                cooperative_id=cooperative.id,
                role_id=admin_role.id,
            )
            db.add(admin_account)

        ambato = get_or_create(
            db,
            City,
            name="Ambato",
            province="Tungurahua",
            canton="Ambato",
            is_catalogued=True,
        )
        latacunga = get_or_create(
            db,
            City,
            name="Latacunga",
            province="Cotopaxi",
            canton="Latacunga",
            is_catalogued=True,
        )
        quito = get_or_create(
            db,
            City,
            name="Quito",
            province="Pichincha",
            canton="Quito",
            is_catalogued=True,
        )

        group = db.scalar(
            select(BusGroup).where(
                BusGroup.cooperative_id == cooperative.id,
                BusGroup.normalized_name == "principal",
            )
        )
        if group is None:
            group = BusGroup(
                cooperative_id=cooperative.id,
                name="Principal",
                normalized_name="principal",
                rest_buses_count=1,
            )
            db.add(group)
            db.flush()

        template = db.scalar(
            select(BusTemplate).where(
                BusTemplate.cooperative_id == cooperative.id,
                BusTemplate.name == "Tung Tung 40",
            )
        )
        if template is None:
            template = BusTemplate(
                cooperative_id=cooperative.id,
                name="Tung Tung 40",
                floors=1,
                has_bathroom=True,
                rows=10,
                columns=4,
            )
            db.add(template)
            db.flush()
            for number in range(1, 41):
                row = ((number - 1) // 4) + 1
                column = ((number - 1) % 4) + 1
                db.add(
                    TemplateSeat(
                        template_id=template.id,
                        number=number,
                        floor=1,
                        row=row,
                        column=column,
                        seat_type=SeatType.VIP if number <= 12 else SeatType.NORMAL,
                    )
                )

        bus = db.scalar(
            select(Bus).where(
                Bus.cooperative_id == cooperative.id,
                Bus.number == "TT-01",
            )
        )
        if bus is None:
            bus = Bus(
                cooperative_id=cooperative.id,
                number="TT-01",
                plate="TTT-2001",
                chassis_brand="Mercedes-Benz",
                chassis_number="TT-CHASSIS-200",
                body_brand="Metalsur",
                brand="Mercedes-Benz",
                model="Tourismo",
                year=2025,
                passenger_capacity=40,
                floors=1,
                origin=BusOrigin.NATIONAL,
                status=BusStatus.OPERATIONAL,
                is_active=True,
                template_id=template.id,
                group_id=group.id,
            )
            db.add(bus)
            db.flush()

        route = db.scalar(
            select(Route).where(
                Route.cooperative_id == cooperative.id,
                Route.origin_city_id == ambato.id,
                Route.destination_city_id == quito.id,
            )
        )
        if route is None:
            route = Route(
                cooperative_id=cooperative.id,
                bus_group_id=group.id,
                origin_city_id=ambato.id,
                destination_city_id=quito.id,
                route_type=RouteType.WITH_STOPS,
                duration_minutes=240,
                total_distance_km=Decimal("200.00"),
                is_active=True,
                stops=[
                    RouteStop(
                        city_id=latacunga.id,
                        stop_order=1,
                        minutes_from_origin=120,
                        distance_from_origin_km=Decimal("80.00"),
                    ),
                ],
            )
            db.add(route)
            db.flush()

            full_normal = Decimal("16.00")
            full_vip = Decimal("20.00")
            cities = [
                (ambato, Decimal("0.00")),
                (latacunga, Decimal("80.00")),
                (quito, Decimal("200.00")),
            ]
            for index, (origin, origin_km) in enumerate(cities):
                for destination, destination_km in cities[index + 1 :]:
                    distance = destination_km - origin_km
                    factor = distance / Decimal("200.00")
                    for seat_type, full_price in (
                        (SeatType.NORMAL, full_normal),
                        (SeatType.VIP, full_vip),
                    ):
                        db.add(
                            Fare(
                                route_id=route.id,
                                origin_city_id=origin.id,
                                destination_city_id=destination.id,
                                seat_type=seat_type,
                                price=(full_price * factor).quantize(Decimal("0.01")),
                            )
                        )

        db.commit()

    print("Datos ejemplo creados para Tung Tung:")
    print("- Ruta: Ambato -> Latacunga -> Quito")
    print("- Distancia total: 200 km")
    print("- Latacunga: km 80")
    print("- Cuenta: tungtung@transporte.com")
    print("- Contraseña: TungTung123!")


if __name__ == "__main__":
    main()
