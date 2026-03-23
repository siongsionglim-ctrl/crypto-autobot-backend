from typing import List, Optional, Dict, Any


def find_swing_highs(candles: List[dict], left: int = 2, right: int = 2) -> List[dict]:
    swings = []
    for i in range(left, len(candles) - right):
        h = float(candles[i]["high"])
        if all(h > float(candles[j]["high"]) for j in range(i - left, i)) and \
           all(h >= float(candles[j]["high"]) for j in range(i + 1, i + 1 + right)):
            swings.append({
                "index": i,
                "price": h,
            })
    return swings


def find_swing_lows(candles: List[dict], left: int = 2, right: int = 2) -> List[dict]:
    swings = []
    for i in range(left, len(candles) - right):
        l = float(candles[i]["low"])
        if all(l < float(candles[j]["low"]) for j in range(i - left, i)) and \
           all(l <= float(candles[j]["low"]) for j in range(i + 1, i + 1 + right)):
            swings.append({
                "index": i,
                "price": l,
            })
    return swings


def latest_structure(candles: List[dict]) -> Dict[str, Any]:
    swing_highs = find_swing_highs(candles)
    swing_lows = find_swing_lows(candles)

    last_close = float(candles[-1]["close"])
    prev_close = float(candles[-2]["close"])

    latest_high = swing_highs[-1] if swing_highs else None
    latest_low = swing_lows[-1] if swing_lows else None

    bullish_bos = latest_high is not None and prev_close <= latest_high["price"] and last_close > latest_high["price"]
    bearish_bos = latest_low is not None and prev_close >= latest_low["price"] and last_close < latest_low["price"]

    return {
        "latest_swing_high": latest_high,
        "latest_swing_low": latest_low,
        "bullish_bos": bullish_bos,
        "bearish_bos": bearish_bos,
        "swing_highs": swing_highs[-5:],
        "swing_lows": swing_lows[-5:],
    }


def detect_choch(candles: List[dict]) -> Dict[str, bool]:
    if len(candles) < 30:
        return {"bullish_choch": False, "bearish_choch": False}

    struct = latest_structure(candles[:-1])
    current = latest_structure(candles)

    bullish_choch = False
    bearish_choch = False

    if struct["bearish_bos"] and current["bullish_bos"]:
        bullish_choch = True
    if struct["bullish_bos"] and current["bearish_bos"]:
        bearish_choch = True

    return {
        "bullish_choch": bullish_choch,
        "bearish_choch": bearish_choch,
    }


def detect_liquidity_sweep(candles: List[dict]) -> Dict[str, Any]:
    if len(candles) < 30:
        return {
            "bullish_sweep": False,
            "bearish_sweep": False,
            "swept_low": None,
            "swept_high": None,
        }

    struct = latest_structure(candles[:-1])
    last = candles[-1]

    bullish_sweep = False
    bearish_sweep = False
    swept_low = None
    swept_high = None

    if struct["latest_swing_low"] is not None:
        low_level = struct["latest_swing_low"]["price"]
        if float(last["low"]) < low_level and float(last["close"]) > low_level:
            bullish_sweep = True
            swept_low = low_level

    if struct["latest_swing_high"] is not None:
        high_level = struct["latest_swing_high"]["price"]
        if float(last["high"]) > high_level and float(last["close"]) < high_level:
            bearish_sweep = True
            swept_high = high_level

    return {
        "bullish_sweep": bullish_sweep,
        "bearish_sweep": bearish_sweep,
        "swept_low": swept_low,
        "swept_high": swept_high,
    }


def detect_displacement(candles: List[dict], avg_body_value: float | None, avg_vol_value: float | None) -> Dict[str, bool]:
    if len(candles) < 2 or avg_body_value is None or avg_vol_value is None:
        return {"bullish_displacement": False, "bearish_displacement": False}

    last = candles[-1]
    body = abs(float(last["close"]) - float(last["open"]))
    vol = float(last["volume"])

    bullish = (
        float(last["close"]) > float(last["open"])
        and body > avg_body_value * 1.5
        and vol > avg_vol_value * 1.3
    )
    bearish = (
        float(last["close"]) < float(last["open"])
        and body > avg_body_value * 1.5
        and vol > avg_vol_value * 1.3
    )

    return {
        "bullish_displacement": bullish,
        "bearish_displacement": bearish,
    }


def find_bullish_order_block(candles: List[dict]) -> Optional[dict]:
    if len(candles) < 15:
        return None

    for i in range(len(candles) - 6, 3, -1):
        c = candles[i]
        next_candles = candles[i + 1:i + 4]

        is_bearish = float(c["close"]) < float(c["open"])
        if not is_bearish:
            continue

        displacement_up = any(float(n["close"]) > float(c["high"]) for n in next_candles)
        if displacement_up:
            return {
                "type": "bullish",
                "index": i,
                "low": float(c["low"]),
                "high": float(c["high"]),
                "open": float(c["open"]),
                "close": float(c["close"]),
            }
    return None


def find_bearish_order_block(candles: List[dict]) -> Optional[dict]:
    if len(candles) < 15:
        return None

    for i in range(len(candles) - 6, 3, -1):
        c = candles[i]
        next_candles = candles[i + 1:i + 4]

        is_bullish = float(c["close"]) > float(c["open"])
        if not is_bullish:
            continue

        displacement_down = any(float(n["close"]) < float(c["low"]) for n in next_candles)
        if displacement_down:
            return {
                "type": "bearish",
                "index": i,
                "low": float(c["low"]),
                "high": float(c["high"]),
                "open": float(c["open"]),
                "close": float(c["close"]),
            }
    return None


def in_order_block_zone(price: float, order_block: Optional[dict], tolerance_ratio: float = 0.003) -> bool:
    if not order_block:
        return False
    low = order_block["low"]
    high = order_block["high"]
    pad = price * tolerance_ratio
    return (low - pad) <= price <= (high + pad)