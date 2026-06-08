"""
Binance Futures Testnet API client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamp generation and server-time sync (optional)
  - Raw HTTP calls via the `requests` library
  - Structured error parsing from Binance error envelopes
  - Full DEBUG logging of every request and response
"""

import hashlib
import hmac
import time
import urllib.parse
from typing import Any, Optional

import requests

from .logger import get_logger
from .models import OrderRequest, OrderResponse

log = get_logger(__name__)

# ── Defaults ─────────────────────────────────────────────────────────────────
BASE_URL        = "https://testnet.binancefuture.com"
RECV_WINDOW     = 5_000    # milliseconds; keeps requests valid on slow links
REQUEST_TIMEOUT = 10       # seconds


class BinanceAPIError(Exception):
    """Raised when Binance returns a non-200 response or an error envelope."""

    def __init__(self, code: int, message: str) -> None:
        self.code    = code
        self.message = message
        super().__init__(f"[Binance error {code}] {message}")


class BinanceFuturesClient:
    """
    Thin, synchronous wrapper around the Binance Futures REST API.

    Parameters
    ----------
    api_key:    Your Binance Futures Testnet API key.
    api_secret: Your Binance Futures Testnet API secret.
    base_url:   Override the testnet URL if needed (default is testnet).
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = BASE_URL,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("Both api_key and api_secret must be provided.")

        self._api_key    = api_key
        self._api_secret = api_secret.encode()   # bytes for hmac
        self._base_url   = base_url.rstrip("/")

        self._session = requests.Session()
        self._session.headers.update({
            "X-MBX-APIKEY": self._api_key,
            "Content-Type": "application/x-www-form-urlencoded",
        })

        log.debug("BinanceFuturesClient initialised (base_url=%s)", self._base_url)

    # ── Public interface ─────────────────────────────────────────────────────

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds."""
        data = self._get("/fapi/v1/time")
        return int(data["serverTime"])

    def get_account_info(self) -> dict:
        """Fetch account details (balance, positions, etc.)."""
        return self._signed_get("/fapi/v2/account")

    def place_order(self, request: OrderRequest) -> OrderResponse:
        """
        Submit a new order and return a parsed OrderResponse.

        Raises BinanceAPIError on API-level failures.
        """
        params = request.to_api_params()
        log.info(
            "Placing %s %s order — symbol=%s  qty=%s  price=%s",
            request.side,
            request.order_type,
            request.symbol,
            request.quantity,
            request.price if request.price else "MARKET",
        )
        log.debug("Order request params: %s", params)

        raw = self._signed_post("/fapi/v1/order", params)
        log.debug("Order raw response: %s", raw)

        response = OrderResponse.from_api_response(raw)
        log.info(
            "Order accepted — orderId=%s  status=%s  executedQty=%s",
            response.order_id,
            response.status,
            response.executed_qty,
        )
        return response

    # ── Internal HTTP helpers ────────────────────────────────────────────────

    def _get(self, path: str, params: Optional[dict] = None) -> Any:
        url = self._base_url + path
        log.debug("GET %s  params=%s", url, params)
        try:
            resp = self._session.get(url, params=params, timeout=REQUEST_TIMEOUT)
        except requests.ConnectionError as exc:
            raise ConnectionError(f"Cannot reach Binance testnet: {exc}") from exc
        except requests.Timeout:
            raise TimeoutError(
                f"Binance testnet did not respond within {REQUEST_TIMEOUT}s."
            )
        return self._parse(resp)

    def _signed_get(self, path: str, params: Optional[dict] = None) -> Any:
        params = self._sign(params or {})
        return self._get(path, params)

    def _signed_post(self, path: str, params: Optional[dict] = None) -> Any:
        params = self._sign(params or {})
        url = self._base_url + path
        body = urllib.parse.urlencode(params)
        log.debug("POST %s  body=%s", url, body)
        try:
            resp = self._session.post(url, data=body, timeout=REQUEST_TIMEOUT)
        except requests.ConnectionError as exc:
            raise ConnectionError(f"Cannot reach Binance testnet: {exc}") from exc
        except requests.Timeout:
            raise TimeoutError(
                f"Binance testnet did not respond within {REQUEST_TIMEOUT}s."
            )
        return self._parse(resp)

    # ── Signing ──────────────────────────────────────────────────────────────

    def _sign(self, params: dict) -> dict:
        params["timestamp"]  = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret,
            query.encode(),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    # ── Response parsing ─────────────────────────────────────────────────────

    @staticmethod
    def _parse(response: requests.Response) -> Any:
        try:
            data = response.json()
        except ValueError:
            response.raise_for_status()
            return response.text

        if not response.ok:
            code    = data.get("code", response.status_code)
            message = data.get("msg", response.text)
            log.error("Binance API error: code=%s  msg=%s", code, message)
            raise BinanceAPIError(code, message)

        return data
