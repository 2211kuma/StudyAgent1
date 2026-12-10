"""SQLite 数据层：作业、待办、工具调用日志、待确认提案。

表结构与实验一/实验二保持一致的风格：纯 SQL + 行工厂，不放业务判断。
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS assignments (
    assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course        TEXT NOT NULL,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    due_date      TEXT NOT NULL,               -- YYYY-MM-DD
    status        TEXT NOT NULL DEFAULT '未完成', -- 未完成 / 已提交
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_assignment_due ON assignments(due_date);

CREATE TABLE IF NOT EXISTS tasks (
    task_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL,
    course      TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    due_at      TEXT NOT NULL,                 -- YYYY-MM-DD
    priority    TEXT NOT NULL DEFAULT '中',     -- 高 / 中 / 低
    status      TEXT NOT NULL DEFAULT '待完成', -- 待完成 / 进行中 / 已完成
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_task_status ON tasks(status);

CREATE TABLE IF NOT EXISTS tool_logs (
    log_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    turn        INTEGER NOT NULL,
    tool        TEXT NOT NULL,
    args_json   TEXT NOT NULL,
    result_json TEXT NOT NULL,
    ok          INTEGER NOT NULL,
    error_code  TEXT NOT NULL DEFAULT '',
    elapsed_ms  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_log_session ON tool_logs(session_id, turn);

CREATE TABLE IF NOT EXISTS confirmations (
    confirmation_id TEXT PRIMARY KEY,
    session_id      TEXT NOT NULL,
    payload_json    TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending',  -- pending / used / cancelled
    created_at      TEXT NOT NULL,
    used_at         TEXT NOT NULL DEFAULT ''
);
"""

# 附录 C.1 建议测试数据；基准日 2026-11-06，“下周”＝2026-11-09 至 2026-11-15
SEED_ASSIGNMENTS = [
    ("数据结构", "链表实验报告", "实现单链表并在实验报告中说明时间复杂度，提交 PDF。", "2026-11-09", "未完成"),
    ("数据库原理", "SQL综合练习", "完成第 4 章综合查询练习，提交查询脚本与结果截图。", "2026-11-11", "未完成"),
    ("软件工程", "用例建模作业", "为校园活动系统绘制用例图并写用例说明。", "2026-11-13", "未完成"),
    ("操作系统", "进程调度实验", "实现三种进程调度算法并对比平均周转时间。", "2026-11-20", "已提交"),
]

# 演示用既有待办：便于验证“避免重复建议已完成任务”
SEED_TASKS = [
    ("链表实验报告初稿", "数据结构", "先写实验步骤，再补数据表格", "2026-11-08", "高", "进行中"),
    ("SQL 第 4 章练习", "数据库原理", "", "2026-11-10", "中", "待完成"),
    ("整理课程笔记", "软件工程", "", "2026-11-07", "低", "待完成"),
    ("操作系统实验一环境搭建", "操作系统", "", "2026-11-05", "中", "已完成"),
]


def connect(db_path: str | Path) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | Path, seed: bool = True) -> sqlite3.Connection:
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    if seed:
        seed_data(conn)
    conn.commit()
    return conn


def seed_data(conn: sqlite3.Connection) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if conn.execute("SELECT COUNT(*) FROM assignments").fetchone()[0] == 0:
        for course, title, desc, due, status in SEED_ASSIGNMENTS:
            conn.execute(
                "INSERT INTO assignments (course, title, description, due_date, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (course, title, desc, due, status, now),
            )
    if conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
        for title, course, desc, due, priority, status in SEED_TASKS:
            conn.execute(
                "INSERT INTO tasks (title, course, description, due_at, priority, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (title, course, desc, due, priority, status, now, now),
            )
    conn.commit()


def reset_demo(db_path: str | Path) -> sqlite3.Connection:
    """评估脚本用：清空业务表后重新灌入固定数据。"""
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    conn.execute("DELETE FROM assignments")
    conn.execute("DELETE FROM tasks")
    conn.execute("DELETE FROM tool_logs")
    conn.execute("DELETE FROM confirmations")
    conn.commit()
    seed_data(conn)
    return conn
