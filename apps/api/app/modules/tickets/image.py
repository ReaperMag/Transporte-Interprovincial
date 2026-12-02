"""
Imagen PNG del boleto completo para guardarla en el celular.

Lleva los datos del viaje y el QR, así el pasajero la abre desde la galería sin
internet al abordar. Funciona en cualquier celular y no depende de Google ni
de Apple.
"""

import io
from pathlib import Path

import segno
from PIL import Image, ImageDraw, ImageFont

from app.modules.tickets.schemas import TicketRead
from app.modules.trips.service import as_local


WIDTH = 720
MARGIN = 48
PRIMARY = "#0e5a6b"
TEXT = "#14212b"
MUTED = "#5b6670"
LINE = "#dcd9d2"
BACKGROUND = "#f5f4f0"

CATEGORY_LABELS = {
    "regular": "Normal",
    "minor": "Menor de edad",
    "senior": "Tercera edad",
    "disability": "Discapacidad",
}
SEAT_TYPE_LABELS = {"normal": "Normal", "vip": "VIP"}


FONTS_DIR = Path(__file__).resolve().parent / "fonts"


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    # Fuente incluida en el repositorio para que las tildes y la ñ se vean
    # igual en cualquier computadora o servidor.
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(str(FONTS_DIR / name), size)


def _fit(
    draw: ImageDraw.ImageDraw,
    text: str,
    size: int,
    max_width: int,
    bold: bool = False,
) -> ImageFont.FreeTypeFont:
    """Achica la letra hasta que el texto quepa en el ancho disponible."""

    while size > 14:
        font = _font(size, bold)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 2
    return _font(size, bold)


def _qr_image(code: str, size: int) -> Image.Image:
    buffer = io.BytesIO()
    segno.make_qr(code, error="m").save(buffer, kind="png", scale=10, border=2)
    buffer.seek(0)
    qr = Image.open(buffer).convert("RGB")
    return qr.resize((size, size), Image.Resampling.NEAREST)


def render_ticket_png(ticket: TicketRead) -> bytes:
    """Dibuja el boleto con sus datos y su QR."""

    height = 1100
    image = Image.new("RGB", (WIDTH, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    content_width = WIDTH - 2 * MARGIN

    # Encabezado con la cooperativa.
    draw.rectangle((0, 0, WIDTH, 150), fill=PRIMARY)
    draw.text((MARGIN, 36), "BOLETO DE VIAJE", font=_font(18, bold=True), fill="#d9eef2")
    draw.text(
        (MARGIN, 70),
        ticket.cooperativeName,
        font=_fit(draw, ticket.cooperativeName, 36, content_width, bold=True),
        fill="white",
    )

    # Tarjeta blanca con los datos del viaje.
    card_top = 180
    draw.rounded_rectangle(
        (MARGIN - 16, card_top, WIDTH - MARGIN + 16, height - 40),
        radius=18,
        fill="white",
        outline=LINE,
        width=2,
    )

    route = f"{ticket.originCityName} - {ticket.destinationCityName}"
    draw.text(
        (MARGIN, card_top + 30),
        route,
        font=_fit(draw, route, 42, content_width, bold=True),
        fill=PRIMARY,
    )
    departure = as_local(ticket.departureAt).strftime("%d/%m/%Y  %H:%M")
    draw.text((MARGIN, card_top + 92), f"Salida: {departure}", font=_font(26), fill=TEXT)

    rows = [
        ("Pasajero", ticket.passengerName),
        ("Cédula", ticket.passengerIdNumber or "No registrada"),
        ("Bus", ticket.busNumber),
        (
            "Asiento",
            f"{ticket.seatNumber} ({SEAT_TYPE_LABELS.get(ticket.seatType.value, ticket.seatType.value)})",
        ),
        (
            "Tarifa",
            CATEGORY_LABELS.get(ticket.passengerCategory.value, ticket.passengerCategory.value),
        ),
        ("Precio", f"${ticket.price:.2f}"),
    ]
    y = card_top + 150
    draw.line((MARGIN, y, WIDTH - MARGIN, y), fill=LINE, width=2)
    y += 18
    column = (content_width - 24) // 2
    for index, (label, value) in enumerate(rows):
        x = MARGIN + (index % 2) * (column + 24)
        row_y = y + (index // 2) * 70
        draw.text((x, row_y), label.upper(), font=_font(15, bold=True), fill=MUTED)
        draw.text((x, row_y + 24), value, font=_fit(draw, value, 24, column), fill=TEXT)

    # QR centrado con el código debajo.
    y += 3 * 70 + 10
    draw.line((MARGIN, y, WIDTH - MARGIN, y), fill=LINE, width=2)
    qr_size = 360
    qr_top = y + 28
    image.paste(_qr_image(ticket.code, qr_size), ((WIDTH - qr_size) // 2, qr_top))

    code_font = _fit(draw, ticket.code, 20, content_width)
    code_width = draw.textlength(ticket.code, font=code_font)
    draw.text(((WIDTH - code_width) / 2, qr_top + qr_size + 14), ticket.code, font=code_font, fill=MUTED)

    note = "Presenta este código QR al abordar el bus."
    note_font = _font(20, bold=True)
    note_width = draw.textlength(note, font=note_font)
    draw.text(((WIDTH - note_width) / 2, qr_top + qr_size + 54), note, font=note_font, fill=TEXT)

    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()
