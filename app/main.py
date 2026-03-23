import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api.routes_bot import router as bot_router
from app.services.market_stream import market_ws_loop

ws_task = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global ws_task
    ws_task = asyncio.create_task(market_ws_loop())
    yield
    if ws_task:
        ws_task.cancel()

app = FastAPI(title="Standalone Auto Trading Bot", lifespan=lifespan)
app.include_router(bot_router)

@app.get("/health")
async def health():
    return {"ok": True}