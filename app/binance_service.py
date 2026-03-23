async def get_klines(symbol: str, interval: str, limit: int = 250):
    return await public_get("/api/v3/klines", {
        "symbol": symbol,
        "interval": interval,
        "limit": limit,
    })