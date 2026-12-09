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
from server.config import BASE_DIR, settings
from server.db import engine
from server.notify import router as notify_router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

HOST = "0.0.0.0"
PORT = 8000

static_dir = Path(BASE_DIR) / "static"
# 前端是 static/ 下的 Vue + Vite 工程，产物在 static/dist，由后端直接托管
frontend_dir = static_dir / "dist"


def run_migrations() -> None:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    # 应用内运行迁移时不要按 alembic.ini 重配日志，交给 logging.basicConfig
    cfg.attributes["configure_logger"] = False
    command.upgrade(cfg, "head")


@asynccontextmanager
async def lifespan(_: FastAPI):
    run_migrations()
    if not (frontend_dir / "index.html").is_file():
        logger.warning("前端未构建：先执行 cd static && pnpm install && pnpm build")
    logger.info("前端地址: %s/", settings.public_base_url)
    yield
    await engine.dispose()


app = FastAPI(title="网课代下单", lifespan=lifespan)
app.include_router(api_router)
app.include_router(notify_router)

# 首次部署时 dist 可能还没构建，别在 import 阶段直接崩
app.mount(
    "/",
    StaticFiles(directory=frontend_dir, html=True, check_dir=False),
    name="static",
)


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
