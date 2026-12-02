"""La reserva incluye los nombres de sus ciudades para mostrarlos al pasajero."""

from test_reservations import (  # noqa: F401
    ORIGIN,
    login,
    passenger,
    reservation_payload,
    scenario,
)


def test_reservation_includes_the_city_names(scenario):
    client, _, data = scenario
    login(client, "ana@example.com")

    created = client.post(
        "/api/v1/reservations",
        json=reservation_payload(data, "latacunga", "loja", [(1, passenger())]),
        headers=ORIGIN,
    )
    assert created.status_code == 201, created.text
    assert created.json()["originCityName"] == "Latacunga"
    assert created.json()["destinationCityName"] == "Loja"

    [listed] = client.get("/api/v1/reservations/me").json()
    assert (listed["originCityName"], listed["destinationCityName"]) == ("Latacunga", "Loja")
