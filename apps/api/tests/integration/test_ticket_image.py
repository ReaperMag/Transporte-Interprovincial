import io

import pytest
from PIL import Image
from sqlalchemy.orm import Session

from app.modules.tickets.models import Ticket, TicketStatus
from test_payments import payments  # noqa: F401
from test_reservations import login, scenario  # noqa: F401
from test_ticket_wallet import wallet_ticket  # noqa: F401


def image_url(ticket_id):
    return f"/api/v1/tickets/{ticket_id}/image"


def test_el_pasajero_descarga_su_boleto_como_imagen(wallet_ticket):
    client, _, _, ticket = wallet_ticket

    response = client.get(image_url(ticket["id"]))

    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "image/png"
    assert response.headers["content-disposition"] == (
        f'attachment; filename="boleto-{ticket["id"]}.png"'
    )
    assert response.headers["cache-control"] == "private, no-store"
    image = Image.open(io.BytesIO(response.content))
    assert image.format == "PNG"
    assert image.size == (720, 1100)


def test_la_oficina_de_la_cooperativa_tambien_puede_descargarlo(wallet_ticket):
    client, _, _, ticket = wallet_ticket
    login(client, "oficina@andina.ec")

    response = client.get(image_url(ticket["id"]))

    assert response.status_code == 200, response.text


def test_otro_pasajero_no_puede_descargarlo(wallet_ticket):
    client, _, _, ticket = wallet_ticket
    login(client, "luis@example.com")

    assert client.get(image_url(ticket["id"])).status_code == 404


def test_la_descarga_requiere_sesion(wallet_ticket):
    client, _, _, ticket = wallet_ticket
    client.cookies.clear()

    assert client.get(image_url(ticket["id"])).status_code == 401


@pytest.mark.parametrize("ticket_status", [TicketStatus.USED, TicketStatus.CANCELLED])
def test_no_se_descarga_un_boleto_que_ya_no_esta_vigente(wallet_ticket, ticket_status):
    client, engine, _, ticket = wallet_ticket

    with Session(engine) as db:
        db.get(Ticket, ticket["id"]).status = ticket_status
        db.commit()

    response = client.get(image_url(ticket["id"]))

    assert response.status_code == 409
    assert response.json()["detail"] == "Solo puedes descargar boletos vigentes."
