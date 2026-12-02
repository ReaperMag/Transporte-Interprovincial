
from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.advertising.router import router as advertising_router
from app.modules.buses.router import (
    cooperative_buses_router,
    cooperative_bus_groups_router,
)
from app.modules.buses.seat_type_router import (
    router as cooperative_seat_types_router,
)
from app.modules.cooperatives.router import (
    cooperative_router,
    router as cooperatives_router,
)
from app.modules.notifications.router import router as notifications_router
from app.modules.passengers.router import router as passengers_router
from app.modules.reports.router import (
    bus_staff_router as bus_staff_reports_router,
    cooperative_router as cooperative_reports_router,
)
from app.modules.reservations.router import router as reservations_router
from app.modules.routes.cooperative_router import router as cooperative_routes_router
from app.modules.routes.geographic_admin_router import router as geographic_admin_router
from app.modules.routes.geographic_router import router as geographic_router
from app.modules.sales.onboard_router import router as onboard_sales_router
from app.modules.sales.router import router as payments_router
from app.modules.schedules.cooperative_router import router as cooperative_schedules_router
from app.modules.staff.bus_staff_router import (
    bus_staff_self_router,
    router as bus_staff_router,
)
from app.modules.staff.router import router as staff_router, staff_self_router
from app.modules.tickets.router import router as tickets_router
from app.modules.trips.bus_staff_router import (
    office_problems_router,
    router as bus_staff_trips_router,
)
from app.modules.trips.router import router as trips_router
from app.modules.vehicle_catalog.cooperative_router import (
    router as cooperative_vehicle_catalog_router,
)
from app.modules.vehicle_catalog.router import router as vehicle_catalog_router


router = APIRouter(prefix="/api/v1")

router.include_router(auth_router)
router.include_router(advertising_router)
router.include_router(cooperative_bus_groups_router)
router.include_router(cooperative_buses_router)
router.include_router(cooperative_seat_types_router)

# Issue #63: consulta de catálogos globales desde Cooperativa.
router.include_router(cooperative_vehicle_catalog_router)

router.include_router(cooperative_routes_router)
router.include_router(geographic_router)
router.include_router(geographic_admin_router)
router.include_router(cooperative_schedules_router)
router.include_router(staff_router)
router.include_router(bus_staff_router)
router.include_router(bus_staff_self_router)
router.include_router(staff_self_router)
router.include_router(cooperative_router)
router.include_router(cooperatives_router)
router.include_router(notifications_router)
router.include_router(passengers_router)
router.include_router(payments_router)
router.include_router(bus_staff_reports_router)
router.include_router(cooperative_reports_router)
router.include_router(reservations_router)
router.include_router(tickets_router)
router.include_router(trips_router)
router.include_router(bus_staff_trips_router)
router.include_router(office_problems_router)
router.include_router(onboard_sales_router)
router.include_router(vehicle_catalog_router)
