"""命令行交互：适合现场演示与批量跑测试。

用法：
    python cli.py                # 在线模型（需 .env 配置密钥）
    python cli.py --local        # 本地规划器
    python cli.py --today 2026-11-06
"""

from __future__ import annotations

import argparse
from datetime import date

from app import settings
from app.agent import Agent
from app.db import init_db
from app.llm_backend import LLMBackend
from app.planner import LocalPlanner


def main() -> None:
    parser = argparse.ArgumentParser(description="StudyAgent CLI")
    parser.add_argument("--local", action="store_true", help="使用本地规划器（无需模型密钥）")
    parser.add_argument("--today", default=settings.TODAY, help="固定基准日 YYYY-MM-DD")
    args = parser.parse_args()

    today = date.fromisoformat(args.today) if args.today else date.today()
    conn = init_db(settings.DB_PATH)
    backend = LocalPlanner() if args.local else (LLMBackend() if LLMBackend().available else LocalPlanner())
    agent = Agent(conn, backend=backend, session_id="cli", today=today)

    print(f"StudyAgent（{backend.name}｜基准日 {today}） 输入 exit 退出")
    while True:
        try:
            text = input("\n你> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text.lower() in {"exit", "quit"}:
            break
        reply = agent.chat(text)
        print("\nAgent> " + reply.text)
        if reply.steps:
            print("轨迹> " + " → ".join(
                f"{s.tool}({'ok' if s.ok else 'error'})" for s in reply.steps))


if __name__ == "__main__":
    main()
