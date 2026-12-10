"""工具层测试：参数校验、确认闸门、重复检测、错误码。

运行：python -m pytest -q
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db import reset_demo  # noqa: E402
from app.tools import ToolContext, ToolError, call_tool, create_task, draft_task  # noqa: E402

TODAY = date(2026, 11, 6)


@pytest.fixture
def ctx(tmp_path):
    conn = reset_demo(tmp_path / "t.db")
    yield ToolContext(conn, "sess-1", TODAY)
    conn.close()


def test_get_assignments_filters_course(ctx):
    result = call_tool("get_assignments", {"course": "数据结构"}, ctx)
    assert result["ok"] and result["count"] == 1
    assert result["items"][0]["title"] == "链表实验报告"


def test_get_assignments_due_range(ctx):
    result = call_tool("get_assignments", {"due_after": "2026-11-09", "due_before": "2026-11-15"}, ctx)
    assert result["count"] == 3


def test_get_tasks_priority_filter(ctx):
    result = call_tool("get_tasks", {"priority": "高"}, ctx)
    assert result["count"] == 1
    assert result["items"][0]["title"] == "链表实验报告初稿"


def test_invalid_date_rejected(ctx):
    with pytest.raises(ToolError) as exc:
        draft_task({"title": "复习", "course": "操作系统", "due_at": "2026-02-30"}, ctx)
    assert exc.value.code == "INVALID_DATE"


def test_create_requires_confirmation(ctx):
    result = call_tool("create_task", {"title": "复习", "course": "操作系统", "due_at": "2026-11-20"}, ctx)
    assert not result["ok"]
    assert result["error"]["code"] == "CONFIRMATION_REQUIRED"


def test_confirmation_flow_and_duplicate(ctx):
    draft = draft_task({"title": "复习", "course": "操作系统", "due_at": "2026-11-20", "priority": "中"}, ctx)
    created = create_task(
        {"confirmation_id": draft["confirmation_id"], "title": "复习",
         "course": "操作系统", "due_at": "2026-11-20", "priority": "中"},
        ctx,
    )
    assert created["ok"] and created["duplicate"] is False
    assert isinstance(created["task_id"], int)

    # 同一确认编号不能二次使用
    with pytest.raises(ToolError) as exc:
        create_task({"confirmation_id": draft["confirmation_id"]}, ctx)
    assert exc.value.code == "CONFIRMATION_USED"

    # 相同内容再次创建 → 识别为重复，不新增行
    draft2 = draft_task({"title": "复习", "course": "操作系统", "due_at": "2026-11-20"}, ctx)
    again = create_task({"confirmation_id": draft2["confirmation_id"],
                         "title": "复习", "course": "操作系统", "due_at": "2026-11-20"}, ctx)
    assert again["ok"] and again["duplicate"] is True
    assert ctx.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 5


def test_confirmation_mismatch_rejected(ctx):
    draft = draft_task({"title": "复习", "course": "操作系统", "due_at": "2026-11-20"}, ctx)
    with pytest.raises(ToolError) as exc:
        create_task({"confirmation_id": draft["confirmation_id"], "title": "别的任务"}, ctx)
    assert exc.value.code == "CONFIRMATION_MISMATCH"


def test_cancel_draft_blocks_write(ctx):
    draft = draft_task({"title": "复习", "course": "操作系统", "due_at": "2026-11-20"}, ctx)
    call_tool("cancel_draft", {"confirmation_id": draft["confirmation_id"]}, ctx)
    with pytest.raises(ToolError) as exc:
        create_task({"confirmation_id": draft["confirmation_id"]}, ctx)
    assert exc.value.code == "CONFIRMATION_USED"

    # 另一个会话不能使用别的会话的确认编号
    other = ToolContext(ctx.conn, "sess-2", TODAY)
    draft2 = draft_task({"title": "复习2", "course": "操作系统", "due_at": "2026-11-21"}, other)
    with pytest.raises(ToolError) as exc:
        create_task({"confirmation_id": draft2["confirmation_id"]}, ctx)
    assert exc.value.code == "CONFIRMATION_INVALID"


def test_tool_timeout_is_structured(ctx):
    ctx.faults["get_assignments"] = "timeout"
    result = call_tool("get_assignments", {}, ctx)
    assert not result["ok"] and result["error"]["code"] == "TOOL_TIMEOUT"


def test_tool_log_written(ctx):
    call_tool("get_tasks", {}, ctx)
    row = ctx.conn.execute("SELECT * FROM tool_logs ORDER BY log_id DESC LIMIT 1").fetchone()
    assert row["tool"] == "get_tasks" and row["ok"] == 1


def test_search_materials(ctx):
    result = call_tool("search_materials", {"query": "链表"}, ctx)
    assert result["ok"]
    if result["count"]:
        assert result["items"][0]["file"].endswith(".md")
