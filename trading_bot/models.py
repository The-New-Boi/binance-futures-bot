"""
Data models used across the bot.

Keeping these in one place makes the rest of the code import-clean and
means we only touch this file if the Binance response schema changes.
"""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class OrderRequest:
    """Validated, ready-to-send order parameters."""

    symbol: str
    side: str          # "BUY" | "SELL"
    order_type: str    # "MARKET" | "LIMIT"
    quantity: float
    price: Optional[float] = None          # required for LIMIT
    time_in_force: str = "GTC"            # Binance default for LIMIT orders

    def to_api_params(self) -> dict:
        """Serialise to the query-parameter format expected by Binance."""
        params: dict = {
            "symbol":   self.symbol,
            "side":     self.side,
            "type":     self.order_type,
            "quantity": self.quantity,
        }
        if self.order_type == "LIMIT":
            params["price"]       = self.price
            params["timeInForce"] = self.time_in_force
        return params


@dataclass
class OrderResponse:
    """Parsed subset of the Binance order-creation response."""

    order_id:     int
    symbol:       str
    status:       str
    side:         str
    order_type:   str
    orig_qty:     float
    executed_qty: float
    avg_price:    Optional[float]
    raw:          dict = field(repr=False)   # keep original for logging

    @classmethod
    def from_api_response(cls, data: dict) -> "OrderResponse":
        avg = data.get("avgPrice") or data.get("price")
        return cls(
            order_id=     int(data["orderId"]),
            symbol=       data["symbol"],
            status=       data["status"],
            side=         data["side"],
            order_type=   data["type"],
            orig_qty=     float(data["origQty"]),
            executed_qty= float(data.get("executedQty", 0)),
            avg_price=    float(avg) if avg and float(avg) != 0 else None,
            raw=          data,
        )
