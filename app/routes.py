from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from app.state import bot_state
from app.binance_service import place_market_order

router = APIRouter(prefix="/bot", tags=["bot"])


class BotConfig(BaseModel):
    enabled: Optional[bool] = None
    mode: Optional[str] = None
    interval: Optional[str] = None
    risk_pct: Optional[float] = None
    capital_usdt: Optional[float] = None
    watchlist: Optional[List[str]] = None


class ManualOrder(BaseModel):
    symbol: str
    side: str
    quantity: float


@router.get("/status")
async def status():
    return {"ok": True, "state": bot_state}


@router.post("/config")
async def config(data: BotConfig):
    if data.enabled is not None:
        bot_state["enabled"] = data.enabled
    if data.mode is not None:
        bot_state["mode"] = data.mode
    if data.interval:
        bot_state["interval"] = data.interval
    if data.risk_pct is not None:
        bot_state["risk_pct"] = data.risk_pct
    if data.capital_usdt is not None:
        bot_state["capital_usdt"] = data.capital_usdt
    if data.watchlist is not None and len(data.watchlist) > 0:
        bot_state["watchlist"] = [x.upper() for x in data.watchlist]

    return {"ok": True, "state": bot_state}


@router.post("/manual-order")
async def manual_order(data: ManualOrder):
    side = data.side.upper()
    if side not in ["BUY", "SELL"]:
        raise HTTPException(status_code=400, detail="Invalid side")

    result = await place_market_order(data.symbol.upper(), side, data.quantity)
    return {"ok": True, "result": result}


@router.post("/stop")
async def stop():
    bot_state["enabled"] = False
    return {"ok": True}