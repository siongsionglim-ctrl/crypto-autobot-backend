from typing import List, Dict, Any, Optional

def ema(values: List[float], period: int) -> Optional[float]:
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    result = sum(values[:period]) / period
    for v in values[period:]:
        result = v * k + result * (1 - k)
    return result

def rsi(values: List[float], period: int = 14) -> Optional[float]:
    if len(values) < period + 1:
        return None

    gains = []
    losses = []
    for i in range(1, period + 1):
        diff = values[i] - values[i - 1]
        gains.append(max(diff, 0))
        losses.append(abs(min(diff, 0)))

    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period

    for i in range(period + 1, len(values)):
        diff = values[i] - values[i - 1]
        gain = max(diff, 0)
        loss = abs(min(diff, 0))
        avg_gain = ((avg_gain * (period - 1)) + gain) / period
        avg_loss = ((avg_loss * (period - 1)) + loss) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def generate_signal(candles: List[Dict[str, Any]], position: Dict[str, Any] | None) -> Dict[str, Any]:
    if len(candles) < 60:
        return {"signal": "HOLD", "reason": "Not enough candles"}

    closes = [float(c["close"]) for c in candles]
    highs = [float(c["high"]) for c in candles]
    lows = [float(c["low"]) for c in candles]
    volumes = [float(c["volume"]) for c in candles]

    ema9 = ema(closes, 9)
    ema21 = ema(closes, 21)
    ema50 = ema(closes, 50)
    rsi14 = rsi(closes, 14)

    if None in (ema9, ema21, ema50, rsi14):
        return {"signal": "HOLD", "reason": "Indicators incomplete"}

    close = closes[-1]
    prev_close = closes[-2]
    recent_high = max(highs[-20:-1])
    recent_low = min(lows[-20:-1])
    avg_volume = sum(volumes[-20:-1]) / 19
    vol_ok = volumes[-1] > avg_volume * 1.2

    bullish = ema9 > ema21 > ema50
    bearish = ema9 < ema21 < ema50

    breakout_up = close > recent_high and prev_close <= recent_high
    breakout_down = close < recent_low and prev_close >= recent_low

    if position is None:
        if bullish and breakout_up and vol_ok and 52 < rsi14 < 72:
            sl = min(lows[-5:])
            tp = close + (close - sl) * 1.8
            return {
                "signal": "BUY",
                "reason": f"Bullish breakout with volume, RSI={rsi14:.2f}",
                "entry": close,
                "sl": sl,
                "tp": tp,
            }

        return {
            "signal": "HOLD",
            "reason": f"No entry setup, RSI={rsi14:.2f}",
        }

    if position is not None:
        if close <= position["sl"]:
            return {"signal": "SELL", "reason": "Stop loss hit"}
        if close >= position["tp"]:
            return {"signal": "SELL", "reason": "Take profit hit"}
        if bearish or breakout_down or rsi14 < 45:
            return {"signal": "SELL", "reason": f"Weakness exit, RSI={rsi14:.2f}"}

    return {"signal": "HOLD", "reason": "No action"}