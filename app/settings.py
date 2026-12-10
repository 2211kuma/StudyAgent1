"""配置：只从环境变量读取，密钥绝不写进仓库。

.env（本地，已被 .gitignore 排除）
    DEEPSEEK_API_KEY=sk-xxx
    STUDYAGENT_BACKEND=llm        # llm / local
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path | None = None) -> None:
    """极简 .env 读取：不引入额外依赖，已存在的环境变量优先。"""
    path = path or ROOT / ".env"
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


load_dotenv()

BACKEND = os.environ.get("STUDYAGENT_BACKEND", "llm").lower()
API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com")
MODEL = os.environ.get("LLM_MODEL", "deepseek-chat")
TODAY = os.environ.get("STUDYAGENT_TODAY", "") or None
DB_PATH = os.environ.get("STUDYAGENT_DB", str(ROOT / "data" / "studyagent.db"))
