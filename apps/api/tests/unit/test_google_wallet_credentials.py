import json
from types import SimpleNamespace

import pytest

from app.modules.tickets.wallet.service import (
    WalletConfigurationError,
    _google_credentials,
    google_wallet_public_link,
)


def make_config(key_path, email=None):
    return SimpleNamespace(
        google_wallet_private_key_path=str(key_path),
        google_wallet_service_account_email=email,
    )


def test_lee_el_archivo_json_de_la_cuenta_de_servicio(tmp_path):
    key_path = tmp_path / "google-wallet.json"
    key_path.write_text(
        json.dumps(
            {
                "type": "service_account",
                "client_email": "wallet@proyecto.iam.gserviceaccount.com",
                "private_key": "LLAVE-PEM",
            }
        ),
        encoding="utf-8",
    )

    assert _google_credentials(make_config(key_path)) == (
        "wallet@proyecto.iam.gserviceaccount.com",
        "LLAVE-PEM",
    )


def test_el_correo_configurado_tiene_prioridad_sobre_el_json(tmp_path):
    key_path = tmp_path / "google-wallet.json"
    key_path.write_text(
        json.dumps({"client_email": "del-json@example.com", "private_key": "LLAVE"}),
        encoding="utf-8",
    )

    email, _ = _google_credentials(make_config(key_path, "configurado@example.com"))

    assert email == "configurado@example.com"


def test_sigue_aceptando_una_llave_pem(tmp_path):
    key_path = tmp_path / "llave.pem"
    key_path.write_text("-----BEGIN PRIVATE KEY-----\nabc\n", encoding="utf-8")

    email, private_key = _google_credentials(make_config(key_path, "wallet@example.com"))

    assert email == "wallet@example.com"
    assert private_key.startswith("-----BEGIN PRIVATE KEY-----")


@pytest.mark.parametrize(
    "content",
    ['{"client_email": "wallet@example.com"}', "{no es json"],
)
def test_rechaza_un_json_incompleto(tmp_path, content):
    key_path = tmp_path / "google-wallet.json"
    key_path.write_text(content, encoding="utf-8")

    with pytest.raises(WalletConfigurationError):
        _google_credentials(make_config(key_path))


def make_link_config(**values):
    defaults = {
        "google_wallet_issuer_id": "3388000000000000000",
        "google_wallet_private_key_path": "credenciales/google-wallet.json",
        "public_app_url": None,
        "frontend_origin": "http://localhost:5173",
    }
    defaults.update(values)
    return SimpleNamespace(**defaults)


def test_enlace_publico_usa_la_direccion_configurada():
    config = make_link_config(public_app_url="https://transporte.example.com/")

    assert google_wallet_public_link("abc-123_x", config) == (
        "https://transporte.example.com/api/v1/tickets/wallet/google/abc-123_x"
    )


def test_enlace_publico_usa_el_frontend_si_no_hay_direccion_publica():
    assert google_wallet_public_link("abc", make_link_config()) == (
        "http://localhost:5173/api/v1/tickets/wallet/google/abc"
    )


def test_sin_google_wallet_no_hay_enlace_publico():
    config = make_link_config(google_wallet_issuer_id=None)

    assert google_wallet_public_link("abc", config) is None
