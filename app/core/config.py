import os

class Settings:
    APP_NAME = "Auto Trading Bot"
    BINANCE_API_KEY = os.getenv("BINANCE_API_KEY", "")
    BINANCE_API_SECRET = os.getenv("BINANCE_API_SECRET", "")
    BINANCE_BASE_URL = os.getenv("BINANCE_BASE_URL", "https://api.binance.com")
    DEFAULT_SYMBOL = os.getenv("DEFAULT_SYMBOL", "BTCUSDT")
    DEFAULT_INTERVAL = os.getenv("DEFAULT_INTERVAL", "1m")
    USE_TEST_ORDER = os.getenv("USE_TEST_ORDER", "true").lower() == "true"

settings = Settings()