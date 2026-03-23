import json
import asyncio
import websockets
from app.core.state import bot_state, market_state
from app.services.strategy_service import generate_signal
from app.services.risk_service import calc_position_size
from app.services.binance_service import place_market_order

def add_log(message: str):
    bot_state["logs"].insert(0, message)
    bot_state["logs"] = bot_state["logs"][:100]

async def execute_signal(sig: dict):
    signal = sig["signal"]

    if not bot_state["enabled"]:
        return

    if signal == "BUY" and bot_state["position"] is None:
        qty = calc_position_size(
            entry_price=sig["entry"],
            stop_price=sig["sl"],
            capital_usdt=bot_state["capital_usdt"],
            risk_pct=bot_state["risk_pct"],
        )
        if qty <= 0:
            add_log("BUY skipped: invalid qty")
            return

        result = await place_market_order(bot_state["symbol"], "BUY", qty)
        bot_state["position"] = {
            "side": "BUY",
            "qty": qty,
            "entry": sig["entry"],
            "sl": sig["sl"],
            "tp": sig["tp"],
        }
        add_log(f"BUY executed/tested: {result}")

    elif signal == "SELL" and bot_state["position"] is not None:
        qty = bot_state["position"]["qty"]
        result = await place_market_order(bot_state["symbol"], "SELL", qty)
        bot_state["position"] = None
        add_log(f"SELL executed/tested: {result}")

async def seed_candles():
    from app.services.binance_service import public_get
    data = await public_get("/api/v3/klines", {
        "symbol": bot_state["symbol"],
        "interval": bot_state["interval"],
        "limit": 200,
    })

    candles = []
    for x in data:
        candles.append({
            "open": float(x[1]),
            "high": float(x[2]),
            "low": float(x[3]),
            "close": float(x[4]),
            "volume": float(x[5]),
        })

    market_state["candles"] = candles
    if candles:
        bot_state["last_price"] = candles[-1]["close"]

async def market_ws_loop():
    while True:
        symbol = bot_state["symbol"].lower()
        interval = bot_state["interval"]
        ws_url = f"wss://data-stream.binance.vision/ws/{symbol}@kline_{interval}"

        try:
            await seed_candles()
            add_log(f"Connected to {ws_url}")

            async with websockets.connect(ws_url, ping_interval=20, ping_timeout=20) as ws:
                while True:
                    raw = await ws.recv()
                    data = json.loads(raw)
                    k = data.get("k")
                    if not k:
                        continue

                    bot_state["last_price"] = float(k["c"])

                    if k.get("x") is True:
                        candle = {
                            "open": float(k["o"]),
                            "high": float(k["h"]),
                            "low": float(k["l"]),
                            "close": float(k["c"]),
                            "volume": float(k["v"]),
                        }
                        market_state["candles"].append(candle)
                        market_state["candles"] = market_state["candles"][-300:]

                        sig = generate_signal(market_state["candles"], bot_state["position"])
                        bot_state["last_signal"] = sig["signal"]
                        bot_state["last_reason"] = sig["reason"]
                        await execute_signal(sig)

        except Exception as e:
            add_log(f"WS error: {e}")
            await asyncio.sleep(5)