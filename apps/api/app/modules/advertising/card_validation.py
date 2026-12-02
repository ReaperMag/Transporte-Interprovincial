import re
from calendar import monthrange
from datetime import date, datetime, timezone


_EXPIRY_PATTERN = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


_VISA_LENGTHS = (13, 16, 19)
_MASTERCARD_LENGTH = 16


def _is_digits(value: str) -> bool:
    return value.isascii() and value.isdigit()


def has_valid_luhn_checksum(card_number: str) -> bool:
    if not _is_digits(card_number):
        return False

    checksum = 0
    for index, character in enumerate(reversed(card_number)):
        digit = int(character)
        if index % 2:
            digit *= 2
            if digit > 9:
                digit -= 9
        checksum += digit
    return checksum % 10 == 0


def has_mastercard_prefix(card_number: str) -> bool:
    if len(card_number) != _MASTERCARD_LENGTH or not _is_digits(card_number):
        return False

    prefix_two = int(card_number[:2])
    prefix_four = int(card_number[:4])
    return 51 <= prefix_two <= 55 or 2221 <= prefix_four <= 2720


def has_visa_prefix(card_number: str) -> bool:
    return (
        len(card_number) in _VISA_LENGTHS
        and _is_digits(card_number)
        and card_number.startswith("4")
    )


def is_valid_expiry(expiry_date: str, today: date | None = None) -> bool:
    if _EXPIRY_PATTERN.fullmatch(expiry_date) is None:
        return False

    year, month = (int(value) for value in expiry_date.split("-"))
    current_date = today or datetime.now(timezone.utc).date()
    if year < current_date.year:
        return False
    expiration_date = date(year, month, monthrange(year, month)[1])
    return expiration_date >= current_date


def validate_simulated_card(
    card_number: str,
    expiry_date: str,
    security_code: str,
    today: date | None = None,
) -> bool:
    return (
        (has_visa_prefix(card_number) or has_mastercard_prefix(card_number))
        and has_valid_luhn_checksum(card_number)
        and is_valid_expiry(expiry_date, today)
        and len(security_code) == 3
        and _is_digits(security_code)
    )
