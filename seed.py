"""初始化样例数据库：python seed.py  [--reset]"""

from __future__ import annotations

import argparse

from app import settings
from app.db import init_db, reset_demo


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="清空后重新灌入演示数据")
    args = parser.parse_args()

    conn = reset_demo(settings.DB_PATH) if args.reset else init_db(settings.DB_PATH)
    assignments = conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0]
    tasks = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    print(f"数据库：{settings.DB_PATH}")
    print(f"作业 {assignments} 条，待办 {tasks} 条")


if __name__ == "__main__":
    main()
