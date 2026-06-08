# Binance Futures Testnet — Trading Bot

A minimal, cleanly structured Python CLI tool for placing **Market** and **Limit** orders
on the [Binance Futures Testnet](https://testnet.binancefuture.com) (USDT-M perpetuals).

---

## Project layout

```
binance_futures_bot/
├── main.py                  # CLI entry point (argparse)
├── requirements.txt
├── .env.example             # copy to .env and fill in your keys
├── .gitignore
└── trading_bot/
    ├── __init__.py
    ├── client.py            # Binance REST API client (signing, HTTP, error parsing)
    ├── models.py            # OrderRequest / OrderResponse dataclasses
    ├── validator.py         # Input validation, isolated from CLI and API layers
    └── logger.py            # Coloured console + file logging
```

---

## Quick start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set up credentials

```bash
cp .env.example .env
# Open .env and paste your testnet API key and secret
```

> Get your Testnet credentials at: https://testnet.binancefuture.com

### 3. Place an order

```bash
# Market BUY
python main.py --symbol BTCUSDT --side BUY --type MARKET --qty 0.001

# Limit SELL
python main.py --symbol ETHUSDT --side SELL --type LIMIT --qty 0.01 --price 3200
```

---

## CLI reference

```
usage: trading_bot [-h] --symbol SYMBOL --side SIDE --type TYPE --qty QTY [--price PRICE]
                        [--api-key KEY] [--api-secret SECRET]

Order parameters:
  --symbol   -s  Trading pair, e.g. BTCUSDT
  --side        Order side: BUY or SELL
  --type    -t  Order type: MARKET or LIMIT
  --qty     -q  Order quantity (base asset units)
  --price   -p  Limit price (required for LIMIT, omit for MARKET)

API credentials (optional — prefer .env):
  --api-key     Overrides BINANCE_API_KEY env var
  --api-secret  Overrides BINANCE_API_SECRET env var
```

---

## Credential resolution order

1. `--api-key` / `--api-secret` CLI flags
2. `BINANCE_API_KEY` / `BINANCE_API_SECRET` environment variables
3. Values loaded from `.env` in the working directory

---

## Running tests

```bash
pip install pytest
pytest tests/ -v
```

---

## Logging

Every run appends to **`trading_bot.log`** in the working directory.
The file captures `DEBUG`-level detail (full request params, raw API responses).
The console prints `INFO` and above with colour-coded levels.

---

## Design decisions

| Decision | Rationale |
|---|---|
| Direct REST calls (`requests`) | Avoids the extra abstraction of `python-binance`; signing logic is visible and auditable |
| Layered structure | `client.py` knows nothing about argparse; `validator.py` knows nothing about HTTP — each layer has one job |
| `dataclasses` for models | Cheap, readable, no third-party dependency |
| `python-dotenv` for credentials | Keeps secrets out of shell history and version control |
| Session reuse | A single `requests.Session` reuses TCP connections across calls |

---

## Error handling

| Error type | Handled by |
|---|---|
| Invalid user input | `validator.py` → `ValidationError` |
| Binance API errors (4xx/5xx) | `client.py` → `BinanceAPIError` |
| Network failures | `client.py` → `ConnectionError` / `TimeoutError` |
| Unexpected exceptions | `main.py` top-level handler with `log.exception` |
