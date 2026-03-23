import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.routes import router
from app.market_stream import scanner_loop

scanner_task = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global scanner_task
    scanner_task = asyncio.create_task(scanner_loop())
    yield
    if scanner_task:
        scanner_task.cancel()


app = FastAPI(title="Crypto AutoBot Backend", lifespan=lifespan)
app.include_router(router)


@app.get("/")
async def root():
    return {"ok": True, "message": "Crypto autobot backend is running"}


@app.get("/health")
async def health():
    return {"ok": True}