from typing import Optional
from pydantic import BaseModel

class BotConfig(BaseModel):
    enabled: Optional[bool] = None
    symbol: Optional[str] = None
    interval: Optional[str] = None
    risk_pct: Optional[float] = None
    capital_usdt: Optional[float] = None

class ManualOrderRequest(BaseModel):
    side: str
    quantity: Optional[float] = None