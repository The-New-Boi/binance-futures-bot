"""
Unit tests for the trading bot.

Run with:  pytest tests/ -v

These tests are self-contained and do NOT hit the real Binance API.
All HTTP calls are mocked via unittest.mock.
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from trading_bot.client import BinanceAPIError, BinanceFuturesClient
from trading_bot.models import OrderRequest, OrderResponse
from trading_bot.validator import ValidationError, validate_all


# ── Validator tests ──────────────────────────────────────────────────────────

class TestValidateAll(unittest.TestCase):

    def _valid_market(self, **overrides):
        defaults = dict(
            symbol="BTCUSDT", side="BUY",
            order_type="MARKET", quantity=0.001, price=None,
        )
        defaults.update(overrides)
        return defaults

    def test_valid_market_buy(self):
        result = validate_all(**self._valid_market())
        self.assertEqual(result["symbol"],     "BTCUSDT")
        self.assertEqual(result["side"],       "BUY")
        self.assertEqual(result["order_type"], "MARKET")
        self.assertIsNone(result["price"])

    def test_valid_limit_sell(self):
        result = validate_all(
            symbol="ETHUSDT", side="sell",
            order_type="limit", quantity=0.01, price=3200.0,
        )
        self.assertEqual(result["side"],       "SELL")
        self.assertEqual(result["order_type"], "LIMIT")
        self.assertEqual(result["price"],      3200.0)

    def test_normalises_case(self):
        result = validate_all(**self._valid_market(side="buy", order_type="market"))
        self.assertEqual(result["side"],       "BUY")
        self.assertEqual(result["order_type"], "MARKET")

    def test_invalid_side_raises(self):
        with self.assertRaises(ValidationError):
            validate_all(**self._valid_market(side="HOLD"))

    def test_invalid_symbol_raises(self):
        with self.assertRaises(ValidationError):
            validate_all(**self._valid_market(symbol="btc-usdt"))   # hyphen not allowed

    def test_zero_quantity_raises(self):
        with self.assertRaises(ValidationError):
            validate_all(**self._valid_market(quantity=0))

    def test_negative_quantity_raises(self):
        with self.assertRaises(ValidationError):
            validate_all(**self._valid_market(quantity=-1))

    def test_limit_without_price_raises(self):
        with self.assertRaises(ValidationError):
            validate_all(
                symbol="BTCUSDT", side="BUY",
                order_type="LIMIT", quantity=0.001, price=None,
            )

    def test_market_with_price_raises(self):
        with self.assertRaises(ValidationError):
            validate_all(**self._valid_market(price=50_000))


# ── OrderRequest model tests ─────────────────────────────────────────────────

class TestOrderRequestToApiParams(unittest.TestCase):

    def test_market_params(self):
        req = OrderRequest(
            symbol="BTCUSDT", side="BUY",
            order_type="MARKET", quantity=0.001,
        )
        params = req.to_api_params()
        self.assertNotIn("price",       params)
        self.assertNotIn("timeInForce", params)

    def test_limit_params(self):
        req = OrderRequest(
            symbol="ETHUSDT", side="SELL",
            order_type="LIMIT", quantity=0.01, price=3000.0,
        )
        params = req.to_api_params()
        self.assertEqual(params["price"],       3000.0)
        self.assertEqual(params["timeInForce"], "GTC")


# ── OrderResponse model tests ────────────────────────────────────────────────

class TestOrderResponseFromApi(unittest.TestCase):

    _SAMPLE = {
        "orderId":     123456789,
        "symbol":      "BTCUSDT",
        "status":      "FILLED",
        "side":        "BUY",
        "type":        "MARKET",
        "origQty":     "0.001",
        "executedQty": "0.001",
        "avgPrice":    "65000.00",
    }

    def test_parses_correctly(self):
        resp = OrderResponse.from_api_response(self._SAMPLE)
        self.assertEqual(resp.order_id,     123456789)
        self.assertEqual(resp.status,       "FILLED")
        self.assertAlmostEqual(resp.avg_price, 65000.0)

    def test_zero_avg_price_becomes_none(self):
        data = {**self._SAMPLE, "avgPrice": "0", "price": "0"}
        resp = OrderResponse.from_api_response(data)
        self.assertIsNone(resp.avg_price)


# ── Client tests (mocked HTTP) ───────────────────────────────────────────────

class TestBinanceFuturesClient(unittest.TestCase):

    def _make_client(self):
        return BinanceFuturesClient(
            api_key="test_key",
            api_secret="test_secret",
        )

    def _mock_response(self, payload: dict, status: int = 200):
        mock_resp = MagicMock()
        mock_resp.ok = (status < 400)
        mock_resp.status_code = status
        mock_resp.json.return_value = payload
        return mock_resp

    @patch("trading_bot.client.requests.Session.post")
    def test_place_order_success(self, mock_post):
        mock_post.return_value = self._mock_response({
            "orderId":     987,
            "symbol":      "BTCUSDT",
            "status":      "NEW",
            "side":        "BUY",
            "type":        "MARKET",
            "origQty":     "0.001",
            "executedQty": "0",
            "avgPrice":    "0",
            "price":       "0",
        })

        client = self._make_client()
        req    = OrderRequest(
            symbol="BTCUSDT", side="BUY",
            order_type="MARKET", quantity=0.001,
        )
        resp = client.place_order(req)

        self.assertEqual(resp.order_id, 987)
        self.assertEqual(resp.status,   "NEW")
        mock_post.assert_called_once()

    @patch("trading_bot.client.requests.Session.post")
    def test_api_error_raises_binance_error(self, mock_post):
        mock_post.return_value = self._mock_response(
            {"code": -1121, "msg": "Invalid symbol."}, status=400
        )

        client = self._make_client()
        req    = OrderRequest(
            symbol="INVALID", side="BUY",
            order_type="MARKET", quantity=0.001,
        )
        with self.assertRaises(BinanceAPIError) as ctx:
            client.place_order(req)

        self.assertEqual(ctx.exception.code, -1121)

    def test_missing_credentials_raises(self):
        with self.assertRaises(ValueError):
            BinanceFuturesClient(api_key="", api_secret="secret")


if __name__ == "__main__":
    unittest.main()
