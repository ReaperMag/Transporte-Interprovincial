from datetime import date

import pytest

from app.modules.advertising.card_validation import (
    has_mastercard_prefix,
    has_valid_luhn_checksum,
    has_visa_prefix,
    is_valid_expiry,
    validate_simulated_card,
)


@pytest.mark.parametrize(
    "card_number",
    (
        "5105105105105100",
        "5555555555554444",
        "2221000000000009",
        "2720000000000005",
    ),
)
def test_accepts_mastercard_prefix_ranges_with_valid_luhn(card_number):
    assert has_mastercard_prefix(card_number)
    assert has_valid_luhn_checksum(card_number)


@pytest.mark.parametrize(
    "card_number",
    (
        "5000000000000009",
        "5600000000000004",
        "2220000000000001",
        "2721000000000004",
    ),
)
def test_rejects_non_mastercard_prefix_ranges(card_number):
    assert not has_mastercard_prefix(card_number)


def test_rejects_invalid_luhn_checksum():
    assert not has_valid_luhn_checksum("5555555555554445")
    assert not has_valid_luhn_checksum("4111111111111112")
    assert not has_valid_luhn_checksum("")


@pytest.mark.parametrize(
    "card_number",
    ("4222222222222", "4111111111111111", "4000000000000000006"),
)
def test_accepts_visa_lengths_with_valid_luhn(card_number):
    assert has_visa_prefix(card_number)
    assert validate_simulated_card(card_number, "2027-01", "123", today=date(2026, 12, 1))


@pytest.mark.parametrize(
    "card_number",
    (
        "411111111111116",  # Visa con una longitud no admitida
        "555555555555444",  # Mastercard de 15 dígitos
        "378282246310005",  # American Express
        "30569309025904",  # Diners
        "6011111111111117",  # Discover
    ),
)
def test_rejects_unsupported_cards(card_number):
    assert not validate_simulated_card(card_number, "2027-01", "123", today=date(2026, 12, 1))


def test_accepts_valid_simulated_mastercard_data():
    assert validate_simulated_card(
        "5555555555554444",
        "2027-01",
        "123",
        today=date(2026, 12, 1),
    )


@pytest.mark.parametrize(
    ("expiry_date", "expected"),
    (
        ("2027-01", True),
        ("2026-12", True),
        ("2026-11", False),
        ("2026-13", False),
        ("0000-01", False),
        ("26-12", False),
    ),
)
def test_validates_expiry_month_against_current_date(expiry_date, expected):
    assert is_valid_expiry(expiry_date, today=date(2026, 12, 1)) is expected


@pytest.mark.parametrize("security_code", ("12", "1234", "12a", "１２３"))
def test_rejects_invalid_security_code(security_code):
    assert not validate_simulated_card(
        "5555555555554444",
        "2027-01",
        security_code,
        today=date(2026, 12, 1),
    )
