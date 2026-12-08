import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _get(name: str, default: str = "") -> str:
    return os.getenv(name, default)


class Settings:
    upstream_base: str = _get("UPSTREAM_BASE", "http://xmwk.top:443").rstrip("/")
    upstream_uid: str = _get("UPSTREAM_UID")
    upstream_key: str = _get("UPSTREAM_KEY")

    pay_base: str = _get("PAY_BASE", "https://pay.stargrptech.com").rstrip("/")
    pay_pid: str = _get("PAY_PID")
    pay_key: str = _get("PAY_KEY")

    public_base_url: str = _get("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/")
    database_url: str = _get("DATABASE_URL", "sqlite:///./shop.db")
    admin_password: str = _get("ADMIN_PASSWORD", "admin")

    @property
    def database_uri(self) -> str:
        """把相对 sqlite 路径解析成基于项目根目录的绝对路径。"""
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix):
            path = self.database_url[len(prefix):]
            if path and not Path(path).is_absolute():
                return prefix + (BASE_DIR / path).resolve().as_posix()
        return self.database_url


settings = Settings()
