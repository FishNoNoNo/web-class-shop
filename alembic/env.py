import re
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine

from server import models  # noqa: F401  注册表定义
from server.config import settings
from server.db import Base

config = context.config
# 仅 alembic 命令行需要按 alembic.ini 配置日志；
# 应用内启动时跳过，避免 root logger 被改成 WARNING 并关掉已有 logger
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

VERSIONS_DIR = Path(__file__).resolve().parent / "versions"


def next_rev_id():
    """迁移文件名用 0001、0002… 顺序编号。"""
    ids = []
    for file in VERSIONS_DIR.glob("*.py"):
        match = re.match(r"^(\d+)_", file.name)
        if match:
            ids.append(int(match.group(1)))
    return f"{(max(ids) + 1) if ids else 1:04d}"


def process_revision_directives(ctx, revision, directives):
    # 没显式传 --rev-id 时自动编号
    rev_id = getattr(config.cmd_opts, "rev_id", None)
    if rev_id is None and directives:
        directives[0].rev_id = next_rev_id()


def run_migrations_offline():
    context.configure(
        url=settings.database_uri,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        process_revision_directives=process_revision_directives,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    engine = create_engine(settings.database_uri)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            process_revision_directives=process_revision_directives,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
