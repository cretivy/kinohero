import asyncio
import contextlib
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import router as api_router
from app.bot import create_bot_and_dispatcher
from app.config import settings
from app.database import init_db

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()

    polling_task: asyncio.Task | None = None
    bot = None
    if settings.bot_token:
        bot, dp = create_bot_and_dispatcher()
        app.state.bot = bot
        polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))

    try:
        yield
    finally:
        if polling_task is not None:
            polling_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await polling_task
        if bot is not None:
            await bot.session.close()


app = FastAPI(title="Kino Qahramoni Mini App", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def serve_mini_app():
    return FileResponse(STATIC_DIR / "index.html")
