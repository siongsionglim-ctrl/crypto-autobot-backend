from typing import List, Dict, Any, Optional
from app.indicator_service import ema, rsi, atr, avg_body, avg_volume
from app.smc_service import (
    latest_structure,
    detect_choch,
    detect_liquidity_sweep,
    detect_displacement,
    find_bullish_order_block,
    find_bearish_order_block,
    in_order_block_zone,
)


def calc_rr(entry: float, stop: float, target: float) -> float:
    risk = abs(entry - stop)
    reward = abs(target - entry)
    if risk <= 0:
        return 0.0
    return reward / risk


def analyze_symbol(symbol: str, candles: List[dict]) -> Dict[str, Any]:
    if len(candles) < 220:
        return {
            "symbol": symbol,
            "score": 0,
            "signal": "HOLD",
            "reason": "Not enough candles",
        }

    closes = [float(c["close"]) for c in candles]
    highs = [float(c["high"]) for c in candles]
    lows = [float(c["low"]) for c in candles]
    volumes = [float(c["volume"]) for c in candles]
    price = closes[-1]

    ema20 = ema(closes, 20)
    ema50 = ema(closes, 50)
    ema200 = ema(closes, 200)
    rsi14 = rsi(closes, 14)
    atr14 = atr(highs, lows, closes, 14)
    avg_body_20 = avg_body(candles, 20)
    avg_vol_20 = avg_volume(candles, 20)

    if None in (ema20, ema50, ema200, rsi14, atr14, avg_body_20, avg_vol_20):
        return {
            "symbol": symbol,
            "score": 0,
            "signal": "HOLD",
            "reason": "Indicators incomplete",
        }

    structure = latest_structure(candles)
    choch = detect_choch(candles)
    sweep = detect_liquidity_sweep(candles)
    displacement = detect_displacement(candles, avg_body_20, avg_vol_20)
    bullish_ob = find_bullish_order_block(candles)
    bearish_ob = find_bearish_order_block(candles)

    bullish_trend = price > ema20 > ema50 > ema200
    bearish_trend = price < ema20 < ema50 < ema200

    volume_ok = volumes[-1] > avg_vol_20 * 1.2
    atr_pct = (atr14 / price) * 100 if price > 0 else 0.0
    atr_ok = 0.35 <= atr_pct <= 4.5

    in_bullish_ob = in_order_block_zone(price, bullish_ob)
    in_bearish_ob = in_order_block_zone(price, bearish_ob)

    recent_high = max(highs[-20:-1])
    recent_low = min(lows[-20:-1])
    bullish_breakout = closes[-2] <= recent_high and price > recent_high
    bearish_breakdown = closes[-2] >= recent_low and price < recent_low

    setup_type = None
    entry = None
    stop = None
    target = None
    signal = "HOLD"
    reason = "No high-quality setup"
    score = 0

    # Trend score
    if bullish_trend or bearish_trend:
        score += 20
    elif (price > ema50 > ema200) or (price < ema50 < ema200):
        score += 12

    # Momentum score
    if bullish_trend and 54 <= rsi14 <= 68:
        score += 10
    elif bearish_trend and 32 <= rsi14 <= 46:
        score += 10
    elif 50 <= rsi14 <= 70:
        score += 5

    # Structure score
    if structure["bullish_bos"] or structure["bearish_bos"]:
        score += 15

    if choch["bullish_choch"] or choch["bearish_choch"]:
        score += 10

    # Sweep
    if sweep["bullish_sweep"] or sweep["bearish_sweep"]:
        score += 12

    # Order block
    if in_bullish_ob or in_bearish_ob:
        score += 10

    # Displacement
    if displacement["bullish_displacement"] or displacement["bearish_displacement"]:
        score += 10

    # Volume + volatility
    if volume_ok:
        score += 8
    if atr_ok:
        score += 5

    # Long setup 1: liquidity sweep reclaim + choch + bullish trend support
    if (
        bullish_trend
        and sweep["bullish_sweep"]
        and (choch["bullish_choch"] or structure["bullish_bos"])
        and (displacement["bullish_displacement"] or volume_ok)
    ):
        setup_type = "liquidity_sweep_long"
        entry = price
        stop = float(candles[-1]["low"]) * 0.999
        target = recent_high
        rr = calc_rr(entry, stop, target)
        if rr >= 1.8:
            score += 15
            signal = "BUY"
            reason = "Bullish liquidity sweep + reclaim + structure confirmation"

    # Long setup 2: continuation into bullish order block
    elif (
        bullish_trend
        and in_bullish_ob
        and (structure["bullish_bos"] or bullish_breakout)
        and volume_ok
    ):
        setup_type = "bullish_ob_continuation"
        entry = price
        stop = bullish_ob["low"] * 0.999 if bullish_ob else min(lows[-5:]) * 0.999
        target = price + (price - stop) * 2.0
        rr = calc_rr(entry, stop, target)
        if rr >= 1.8:
            score += 12
            signal = "BUY"
            reason = "Bullish trend + order block continuation"

    # Long setup 3: breakout continuation
    elif (
        bullish_trend
        and bullish_breakout
        and volume_ok
        and displacement["bullish_displacement"]
    ):
        setup_type = "breakout_long"
        entry = price
        stop = min(lows[-5:]) * 0.999
        target = price + (price - stop) * 2.0
        rr = calc_rr(entry, stop, target)
        if rr >= 1.8:
            score += 10
            signal = "BUY"
            reason = "Bullish breakout with displacement and volume"

    else:
        rr = 0.0

    # Exit / bearish watch logic
    if signal == "HOLD":
        if (
            bearish_trend
            and sweep["bearish_sweep"]
            and (choch["bearish_choch"] or structure["bearish_bos"])
        ):
            setup_type = "bearish_sweep_watch"
            score += 8
            reason = "Bearish liquidity sweep / weakness"
        elif bearish_breakdown and volume_ok:
            setup_type = "bearish_breakdown_watch"
            score += 6
            reason = "Bearish breakdown watch"

    return {
        "symbol": symbol,
        "score": round(float(score), 2),
        "signal": signal,
        "reason": reason,
        "setup_type": setup_type,
        "trend": "bullish" if bullish_trend else "bearish" if bearish_trend else "neutral",
        "price": price,
        "ema20": ema20,
        "ema50": ema50,
        "ema200": ema200,
        "rsi14": rsi14,
        "atr14": atr14,
        "atr_pct": atr_pct,
        "bullish_bos": structure["bullish_bos"],
        "bearish_bos": structure["bearish_bos"],
        "bullish_choch": choch["bullish_choch"],
        "bearish_choch": choch["bearish_choch"],
        "bullish_sweep": sweep["bullish_sweep"],
        "bearish_sweep": sweep["bearish_sweep"],
        "in_bullish_ob": in_bullish_ob,
        "in_bearish_ob": in_bearish_ob,
        "volume_ok": volume_ok,
        "entry": entry,
        "stop": stop,
        "target": target,
        "rr": round(rr, 2),
    }


def rank_candidates(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return sorted(
        candidates,
        key=lambda x: (
            x.get("score", 0),
            1 if x.get("signal") == "BUY" else 0,
            x.get("rr", 0),
        ),
        reverse=True,
    )