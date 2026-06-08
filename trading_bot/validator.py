"""
Input validation for CLI arguments.

All validation lives here so neither the CLI layer nor the API client
needs to worry about bad data — they can assume what they receive is valid.
"""

from typing import Optional

# ── Constants ────────────────────────────────────────────────────────────────
VALID_SIDES       = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT"}

# Binance minimum notional varies by symbol; we keep a reasonable floor.
MIN_QUANTITY = 0.0001


class ValidationError(ValueError):
    """Raised when user-supplied input fails validation."""


def validate_symbol(value: str) -> str:
    cleaned = value.strip().upper()
    if not cleaned.isalnum():
        raise ValidationError(
            f"Symbol '{value}' is invalid — must be alphanumeric (e.g. BTCUSDT)."
        )
    if len(cleaned) < 5:
        raise ValidationError(
            f"Symbol '{value}' looks too short. Did you mean something like BTCUSDT?"
        )
    return cleaned


def validate_side(value: str) -> str:
    upper = value.strip().upper()
    if upper not in VALID_SIDES:
        raise ValidationError(
            f"Side '{value}' is not recognised. Choose from: {', '.join(sorted(VALID_SIDES))}."
        )
    return upper


def validate_order_type(value: str) -> str:
    upper = value.strip().upper()
    if upper not in VALID_ORDER_TYPES:
        raise ValidationError(
            f"Order type '{value}' is not supported. Choose from: "
            f"{', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return upper


def validate_quantity(value: float) -> float:
    if value <= 0:
        raise ValidationError("Quantity must be a positive number.")
    if value < MIN_QUANTITY:
        raise ValidationError(
            f"Quantity {value} is below the minimum allowed ({MIN_QUANTITY})."
        )
    return value


def validate_price(value: Optional[float], order_type: str) -> Optional[float]:
    if order_type == "LIMIT":
        if value is None:
            raise ValidationError("Price is required for LIMIT orders (use --price).")
        if value <= 0:
            raise ValidationError("Price must be a positive number.")
    if order_type == "MARKET" and value is not None:
        raise ValidationError(
            "Price should not be supplied for MARKET orders — it will be ignored."
        )
    return value


def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
) -> dict:
    """
    Run all validators and return a dict of cleaned values.
    Raises ValidationError on the first problem found.
    """
    order_type = validate_order_type(order_type)   # normalise early; price check needs it
    return {
        "symbol":     validate_symbol(symbol),
        "side":       validate_side(side),
        "order_type": order_type,
        "quantity":   validate_quantity(quantity),
        "price":      validate_price(price, order_type),
    }
