"""配置：全部来自环境变量，也可写在 collector/.env 里（不提交到仓库）。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

COLLECTOR_DIR = Path(__file__).resolve().parent.parent
PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = COLLECTOR_DIR.parent
SQL_DIR = REPO_DIR / "backend" / "persistence" / "src" / "main" / "resources"
STATE_DIR = COLLECTOR_DIR / ".state"


def _load_dotenv(path: Path) -> None:
    """极简 .env 读取：KEY=VALUE，已有的环境变量优先。"""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(COLLECTOR_DIR / ".env")


def _env(name: str, default: str) -> str:
    return os.environ.get(name) or default


@dataclass(frozen=True)
class Settings:
    db_host: str = field(default_factory=lambda: _env("PAPER_DB_HOST", "localhost"))
    db_port: int = field(default_factory=lambda: int(_env("PAPER_DB_PORT", "3306")))
    db_user: str = field(default_factory=lambda: _env("PAPER_DB_USER", "root"))
    db_password: str = field(default_factory=lambda: _env("PAPER_DB_PASSWORD", ""))
    db_name: str = field(default_factory=lambda: _env("PAPER_DB_NAME", "paper"))

    amap_key: str = field(default_factory=lambda: _env("AMAP_KEY", ""))
    amap_daily_limit: int = field(default_factory=lambda: int(_env("AMAP_DAILY_LIMIT", "3000")))
    amap_interval_ms: int = field(default_factory=lambda: int(_env("AMAP_INTERVAL_MS", "300")))

    user_agent: str = field(default_factory=lambda: _env("COLLECTOR_USER_AGENT", "PaperCollector/0.1"))


def settings() -> Settings:
    return Settings()


def load_categories() -> dict:
    """高德分类编码到线索类别的映射，见 categories.yml。"""
    with open(PACKAGE_DIR / "categories.yml", encoding="utf-8") as f:
        return yaml.safe_load(f)
