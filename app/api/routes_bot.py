from fastapi import APIRouter, HTTPException
from app.core.state import bot_state
from app.models.schemas import BotConfig, ManualOrderRequest
from app.services.binance_service import place_market_order

router = APIRouter(prefix="/bot", tags=["bot"])

@router.get("/status")
async def status():
    return {"ok": True, "state": bot_state}

@router.post("/config")
async def config(data: BotConfig):
    if data.enabled is not None:
        bot_state["enabled"] = data.enabled
    if data.symbol:
        bot_state["symbol"] = data.symbol.upper()
    if data.interval:
        bot_state["interval"] = data.interval
    if data.risk_pct is not None:
        bot_state["risk_pct"] = data.risk_pct
    if data.capital_usdt is not None:
        bot_state["capital_usdt"] = data.capital_usdt

    return {"ok": True, "state": bot_state}

@router.post("/manual-order")
async def manual_order(req: ManualOrderRequest):
    side = req.side.upper()
    if side not in ["BUY", "SELL"]:
        raise HTTPException(status_code=400, detail="Invalid side")

    qty = req.quantity
    if qty is None:
        if side == "SELL" and bot_state["position"] is not None:
            qty = bot_state["position"]["qty"]
        else:
            raise HTTPException(status_code=400, detail="Quantity required")

    result = await place_market_order(bot_state["symbol"], side, qty)

    if side == "SELL":
        bot_state["position"] = None

    return {"ok": True, "result": result}

@router.post("/stop")
async def stop():
    bot_state["enabled"] = False
    return {"ok": True, "message": "Bot stopped"}