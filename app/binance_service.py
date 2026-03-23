import os
import time
import hmac
import hashlib
import httpx

BINANCE_API_KEY = os.getenv("BINANCE_API_KEY")
BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET")
BASE_URL = os.getenv("BINANCE_BASE_URL", "https://api.binance.com")
USE_TEST_ORDER = os.getenv("USE_TEST_ORDER", "true").lower() == "true"


def _sign(params: dict) -> dict:
    query_string = "&".join([f"{k}={params[k]}" for k in params])
    signature = hmac.new(
        BINANCE_API_SECRET.encode(),
        query_string.encode(),
        hashlib.sha256
    ).hexdigest()
    params["signature"] = signature
    return params


async def public_get(path: str, params: dict = None):
    async with httpx.AsyncClient() as client:
        r = await client.get(BASE_URL + path, params=params or {})
        return r.json()


async def signed_post(path: str, params: dict):
    params["timestamp"] = int(time.time() * 1000)
    params = _sign(params)

    headers = {
        "X-MBX-APIKEY": BINANCE_API_KEY
    }

    async with httpx.AsyncClient() as client:
        r = await client.post(BASE_URL + path, params=params, headers=headers)
        return r.json()


# ✅ THIS IS THE MISSING FUNCTION
async def place_market_order(symbol: str, side: str, quantity: float):
    endpoint = "/api/v3/order/test" if USE_TEST_ORDER else "/api/v3/order"

    params = {
        "symbol": symbol,
        "side": side,
        "type": "MARKET",
        "quantity": round(quantity, 6)
    }

    return await signed_post(endpoint, params)


# ✅ ALSO NEEDED BY SCANNER
async def get_klines(symbol: str, interval: str, limit: int = 250):
    return await public_get("/api/v3/klines", {
        "symbol": symbol,
        "interval": interval,
        "limit": limit,
    })