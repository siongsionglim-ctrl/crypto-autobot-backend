import time
import hmac
import hashlib
import math
import httpx
from fastapi import HTTPException
from app.core.config import settings

async def public_get(path: str, params: dict | None = None):
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(f"{settings.BINANCE_BASE_URL}{path}", params=params or {})
        if resp.status_code >= 400:
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        return resp.json()

def _sign(params: dict) -> str:
    query = "&".join(f"{k}={params[k]}" for k in sorted(params.keys()) if params[k] is not None)
    sig = hmac.new(
        settings.BINANCE_API_SECRET.encode(),
        query.encode(),
        hashlib.sha256
    ).hexdigest()
    return f"{query}&signature={sig}"

async def signed_request(method: str, path: str, params: dict):
    if not settings.BINANCE_API_KEY or not settings.BINANCE_API_SECRET:
        raise HTTPException(status_code=500, detail="Missing Binance credentials")

    params["timestamp"] = int(time.time() * 1000)
    params["recvWindow"] = 5000
    query = _sign(params)

    headers = {"X-MBX-APIKEY": settings.BINANCE_API_KEY}
    url = f"{settings.BINANCE_BASE_URL}{path}?{query}"

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.request(method, url, headers=headers)
        if resp.status_code >= 400:
            raise HTTPException(status_code=resp.status_code, detail=resp.text)
        return resp.json() if resp.text else {}

async def get_exchange_info(symbol: str):
    return await public_get("/api/v3/exchangeInfo", {"symbol": symbol})

def round_step_size(qty: float, step: float) -> float:
    return math.floor(qty / step) * step

async def place_market_order(symbol: str, side: str, quantity: float):
    info = await get_exchange_info(symbol)
    symbol_info = info["symbols"][0]
    filters = {f["filterType"]: f for f in symbol_info["filters"]}

    lot = filters["LOT_SIZE"]
    step = float(lot["stepSize"])
    min_qty = float(lot["minQty"])
    qty = round_step_size(quantity, step)

    if qty < min_qty:
        raise HTTPException(status_code=400, detail=f"Quantity too small: {qty}")

    qty_str = f"{qty:.8f}".rstrip("0").rstrip(".")

    path = "/api/v3/order/test" if settings.USE_TEST_ORDER else "/api/v3/order"
    payload = {
        "symbol": symbol,
        "side": side,
        "type": "MARKET",
        "quantity": qty_str,
    }
    return await signed_request("POST", path, payload)