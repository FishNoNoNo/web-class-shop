"""项目入口：python app.py 启动。"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from server.api import router as api_router
from server.config import BASE_DIR
from server.db import engine
from server.notify import router as notify_router

logging.basicConfig(level=logging.INFO)


def run_migrations() -> None:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    command.upgrade(cfg, "head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    run_migrations()
    yield
    await engine.dispose()


app = FastAPI(title="网课代下单", lifespan=lifespan)
app.include_router(api_router)
app.include_router(notify_router)

static_dir = Path(BASE_DIR) / "static"
app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
