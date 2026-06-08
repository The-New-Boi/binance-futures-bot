"""
CLI entry point for the Binance Futures Testnet trading bot.

Usage examples
--------------
# Market BUY
python main.py --symbol BTCUSDT --side BUY --type MARKET --qty 0.001

# Limit SELL
python main.py --symbol ETHUSDT --side SELL --type LIMIT --qty 0.01 --price 3200

# Override API credentials inline (not recommended — use .env instead)
python main.py --symbol BTCUSDT --side BUY --type MARKET --qty 0.001 \\
               --api-key <KEY> --api-secret <SECRET>

Credentials priority
--------------------
1. CLI flags --api-key / --api-secret
2. BINANCE_API_KEY / BINANCE_API_SECRET environment variables
3. .env file in the working directory (loaded automatically)
"""

import argparse
import os
import sys
import textwrap
from pathlib import Path
from typing import Optional

# Load .env file before anything else so os.getenv picks up its values.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass   # python-dotenv is optional; credentials can be passed via env or flags

from trading_bot.client import BinanceAPIError, BinanceFuturesClient
from trading_bot.logger import get_logger
from trading_bot.models import OrderRequest
from trading_bot.validator import ValidationError, validate_all

log = get_logger("main")


# ── Pretty-print helpers ─────────────────────────────────────────────────────

_SEP   = "─" * 56
_GREEN = "\033[32m"
_RED   = "\033[31m"
_BOLD  = "\033[1m"
_DIM   = "\033[2m"
_RESET = "\033[0m"


def _section(title: str) -> None:
    print(f"\n{_BOLD}{title}{_RESET}")
    print(_SEP)


def _kv(label: str, value, *, highlight: bool = False) -> None:
    colour = _GREEN if highlight else _DIM
    print(f"  {label:<22} {colour}{value}{_RESET}")


def print_request_summary(req: OrderRequest) -> None:
    _section("Order Request")
    _kv("Symbol",      req.symbol)
    _kv("Side",        req.side,       highlight=True)
    _kv("Type",        req.order_type)
    _kv("Quantity",    req.quantity)
    if req.order_type == "LIMIT":
        _kv("Price",   req.price)
        _kv("TIF",     req.time_in_force)


def print_order_response(resp) -> None:
    _section("Order Response")
    _kv("Order ID",       resp.order_id,     highlight=True)
    _kv("Status",         resp.status,        highlight=True)
    _kv("Symbol",         resp.symbol)
    _kv("Side",           resp.side)
    _kv("Type",           resp.order_type)
    _kv("Qty (original)", resp.orig_qty)
    _kv("Qty (executed)", resp.executed_qty)
    _kv(
        "Avg price",
        f"{resp.avg_price:.4f}" if resp.avg_price else "N/A (pending)",
    )


def print_success() -> None:
    print(f"\n{_GREEN}{_BOLD}✓  Order placed successfully.{_RESET}\n")


def print_failure(reason: str) -> None:
    print(f"\n{_RED}{_BOLD}✗  Order failed:{_RESET} {reason}\n")


# ── Argument parsing ─────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading_bot",
        description=textwrap.dedent("""\
            Binance Futures Testnet — order placement CLI.
            Credentials are read from BINANCE_API_KEY / BINANCE_API_SECRET
            environment variables or a .env file in the working directory.
        """),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Examples:
              python main.py --symbol BTCUSDT --side BUY  --type MARKET --qty 0.001
              python main.py --symbol ETHUSDT --side SELL --type LIMIT  --qty 0.01 --price 3200
        """),
    )

    order_group = parser.add_argument_group("Order parameters")
    order_group.add_argument(
        "--symbol", "-s",
        required=True,
        metavar="SYMBOL",
        help="Trading pair, e.g. BTCUSDT",
    )
    order_group.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL", "buy", "sell"],
        metavar="SIDE",
        help="Order side: BUY or SELL",
    )
    order_group.add_argument(
        "--type", "-t",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "market", "limit"],
        metavar="TYPE",
        help="Order type: MARKET or LIMIT",
    )
    order_group.add_argument(
        "--qty", "-q",
        dest="quantity",
        required=True,
        type=float,
        metavar="QTY",
        help="Order quantity (base asset units)",
    )
    order_group.add_argument(
        "--price", "-p",
        type=float,
        default=None,
        metavar="PRICE",
        help="Limit price (required for LIMIT orders, ignored for MARKET)",
    )

    auth_group = parser.add_argument_group("API credentials (optional — prefer .env)")
    auth_group.add_argument(
        "--api-key",
        default=None,
        metavar="KEY",
        help="Binance API key (overrides env var BINANCE_API_KEY)",
    )
    auth_group.add_argument(
        "--api-secret",
        default=None,
        metavar="SECRET",
        help="Binance API secret (overrides env var BINANCE_API_SECRET)",
    )

    return parser


# ── Main flow ────────────────────────────────────────────────────────────────

def resolve_credentials(
    cli_key: Optional[str],
    cli_secret: Optional[str],
) -> tuple[str, str]:
    api_key    = cli_key    or os.getenv("BINANCE_API_KEY",    "")
    api_secret = cli_secret or os.getenv("BINANCE_API_SECRET", "")

    missing = []
    if not api_key:
        missing.append("BINANCE_API_KEY")
    if not api_secret:
        missing.append("BINANCE_API_SECRET")

    if missing:
        print_failure(
            "Missing credentials: "
            + ", ".join(missing)
            + ".\nSet them in a .env file or pass --api-key / --api-secret."
        )
        sys.exit(1)

    return api_key, api_secret


def run(args: argparse.Namespace) -> None:
    # 1. Resolve and validate credentials
    api_key, api_secret = resolve_credentials(args.api_key, args.api_secret)

    # 2. Validate order parameters
    try:
        cleaned = validate_all(
            symbol=     args.symbol,
            side=       args.side,
            order_type= args.order_type,
            quantity=   args.quantity,
            price=      args.price,
        )
    except ValidationError as exc:
        log.error("Validation failed: %s", exc)
        print_failure(str(exc))
        sys.exit(1)

    # 3. Build the order request model
    order_request = OrderRequest(**cleaned)

    # 4. Show what we're about to send
    print_request_summary(order_request)

    # 5. Initialise the client and place the order
    client = BinanceFuturesClient(api_key=api_key, api_secret=api_secret)

    try:
        response = client.place_order(order_request)
    except BinanceAPIError as exc:
        log.error("API error while placing order: %s", exc)
        print_failure(str(exc))
        sys.exit(1)
    except (ConnectionError, TimeoutError) as exc:
        log.error("Network error: %s", exc)
        print_failure(f"Network problem — {exc}")
        sys.exit(1)
    except Exception as exc:                           # unexpected
        log.exception("Unexpected error: %s", exc)
        print_failure(f"Unexpected error — {exc}")
        sys.exit(1)

    # 6. Display the result
    print_order_response(response)
    print_success()


def main() -> None:
    parser = build_parser()
    args   = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
