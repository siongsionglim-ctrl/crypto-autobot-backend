import asyncio
from app.state import bot_state
from app.binance_service import get_klines, place_market_order
from app.scanner_service import analyze_symbol, rank_candidates


def add_log(msg: str):
    bot_state["logs"].insert(0, msg)
    bot_state["logs"] = bot_state["logs"][:100]


def calc_position_size(entry: float, stop: float, capital_usdt: float, risk_pct: float) -> float:
    risk_amount = capital_usdt * (risk_pct / 100.0)
    per_unit_risk = abs(entry - stop)
    if per_unit_risk <= 0:
        return 0.0
    return risk_amount / per_unit_risk


async def fetch_symbol_candles(symbol: str, interval: str):
    data = await get_klines(symbol, interval, 250)
    candles = []
    for x in data:
        candles.append({
            "open": float(x[1]),
            "high": float(x[2]),
            "low": float(x[3]),
            "close": float(x[4]),
            "volume": float(x[5]),
            "close_time": int(x[6]),
        })
    return candles


async def execute_best_candidate(best: dict):
    if not bot_state["enabled"]:
        return

    if bot_state["mode"] != "scanner_auto":
        return

    if bot_state["position"] is not None:
        return

    if best.get("signal") != "BUY":
        return

    if best.get("score", 0) < 70:
        return

    entry = best.get("entry")
    stop = best.get("stop")
    target = best.get("target")

    if not entry or not stop or not target:
        return

    qty = calc_position_size(
        entry=float(entry),
        stop=float(stop),
        capital_usdt=float(bot_state["capital_usdt"]),
        risk_pct=float(bot_state["risk_pct"]),
    )

    if qty <= 0:
        add_log(f"Skipped {best['symbol']}: invalid qty")
        return

    result = await place_market_order(best["symbol"], "BUY", qty)
    bot_state["position"] = {
        "symbol": best["symbol"],
        "side": "BUY",
        "qty": qty,
        "entry": float(entry),
        "sl": float(stop),
        "tp": float(target),
        "setup_type": best.get("setup_type"),
        "score": best.get("score"),
    }
    bot_state["last_signal"] = "BUY"
    bot_state["last_reason"] = f"{best['symbol']} | {best.get('reason', '')}"
    add_log(f"BUY test/live sent for {best['symbol']} qty={qty:.6f} setup={best.get('setup_type')} result={result}")


async def manage_open_position():
    pos = bot_state["position"]
    if not pos:
        return

    symbol = pos["symbol"]
    candles = await fetch_symbol_candles(symbol, bot_state["interval"])
    if not candles:
        return

    last_close = float(candles[-1]["close"])
    bot_state["last_price"] = last_close

    if last_close <= pos["sl"]:
        result = await place_market_order(symbol, "SELL", float(pos["qty"]))
        add_log(f"SELL by stop loss {symbol} result={result}")
        bot_state["position"] = None
        bot_state["last_signal"] = "SELL"
        bot_state["last_reason"] = f"{symbol} stop loss hit"
        return

    if last_close >= pos["tp"]:
        result = await place_market_order(symbol, "SELL", float(pos["qty"]))
        add_log(f"SELL by take profit {symbol} result={result}")
        bot_state["position"] = None
        bot_state["last_signal"] = "SELL"
        bot_state["last_reason"] = f"{symbol} take profit hit"
        return


async def scanner_loop():
    while True:
        try:
            await manage_open_position()

            candidates = []
            for symbol in bot_state["watchlist"]:
                candles = await fetch_symbol_candles(symbol, bot_state["interval"])
                analysis = analyze_symbol(symbol, candles)
                candidates.append(analysis)

            ranked = rank_candidates(candidates)
            top5 = ranked[:5]
            best = ranked[0] if ranked else None

            bot_state["top_candidates"] = top5

            if best:
                bot_state["best_symbol"] = best["symbol"]
                bot_state["best_score"] = best["score"]
                bot_state["best_setup_type"] = best.get("setup_type")
                bot_state["last_price"] = best.get("price", 0.0)
                bot_state["last_signal"] = best.get("signal", "HOLD")
                bot_state["last_reason"] = best.get("reason", "")
                add_log(
                    f"Scan best={best['symbol']} score={best['score']} signal={best['signal']} setup={best.get('setup_type')}"
                )

                await execute_best_candidate(best)

            await asyncio.sleep(60)

        except Exception as e:
            add_log(f"Scanner loop error: {e}")
            await asyncio.sleep(10)