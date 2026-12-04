import pytest
from pydantic import ValidationError

from app.modules.routes.cooperative_schemas import (
    CooperativeRouteCreate,
    RouteStopCreate,
)


def test_route_accepts_ordered_distances_inside_total():
    route = CooperativeRouteCreate(
        busGroupId=1,
        originCityId=1,
        destinationCityId=4,
        durationMinutes=240,
        totalDistanceKm=200,
        stops=[
            RouteStopCreate(
                cityId=2,
                minutesFromOrigin=60,
                distanceFromOriginKm=80,
            ),
            RouteStopCreate(
                cityId=3,
                minutesFromOrigin=120,
                distanceFromOriginKm=120,
            ),
        ],
    )

    assert route.total_distance_km == 200
    assert [stop.distance_from_origin_km for stop in route.stops] == [80, 120]


@pytest.mark.parametrize(
    "distances",
    ([120, 80], [80, 210]),
)
def test_route_rejects_unordered_or_out_of_range_distances(distances):
    with pytest.raises(ValidationError):
        CooperativeRouteCreate(
            busGroupId=1,
            originCityId=1,
            destinationCityId=4,
            durationMinutes=240,
            totalDistanceKm=200,
            stops=[
                RouteStopCreate(
                    cityId=2,
                    minutesFromOrigin=60,
                    distanceFromOriginKm=distances[0],
                ),
                RouteStopCreate(
                    cityId=3,
                    minutesFromOrigin=120,
                    distanceFromOriginKm=distances[1],
                ),
            ],
        )
