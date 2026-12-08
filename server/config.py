import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _get(name, default=""):
    return os.getenv(name, default)


class Settings:
    upstream_base = _get("UPSTREAM_BASE", "https://xmwk.top").rstrip("/")
    upstream_uid = _get("UPSTREAM_UID")
    upstream_key = _get("UPSTREAM_KEY")

    pay_base = _get("PAY_BASE", "https://pay.stargrptech.com").rstrip("/")
    pay_pid = _get("PAY_PID")
    pay_key = _get("PAY_KEY")

    public_base_url = _get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    database_url = _get("DATABASE_URL", "sqlite:///./shop.db")
    admin_password = _get("ADMIN_PASSWORD", "admin")

    @property
    def database_uri(self):
        """同步 URI（alembic 迁移用），相对 sqlite 路径解析到项目根目录。"""
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix):
            path = self.database_url[len(prefix):]
            if path and not Path(path).is_absolute():
                return prefix + (BASE_DIR / path).resolve().as_posix()
        return self.database_url

    @property
    def async_database_uri(self):
        """异步 URI（应用运行时用）。"""
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix):
            return "sqlite+aiosqlite:///" + self.database_uri[len(prefix):]
        return self.database_url


settings = Settings()
