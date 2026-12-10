"""Agent 内核：会话状态、工具执行循环、确认闸门、轨迹记录。

后端通过 Backend 协议插拔（见 planner.py / llm_backend.py）：
- LocalPlanner：本地确定性规划器，无网络也能跑通全部用例
- LLMBackend：OpenAI 兼容的在线模型（DeepSeek），具备 function calling
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Callable

from .tools import ToolContext, call_tool


@dataclass
class Step:
    tool: str
    args: dict
    result: dict
    ok: bool

    def summary(self) -> dict:
        return {"tool": self.tool, "args": self.args, "ok": self.ok, "result": self.result}


@dataclass
class AgentReply:
    text: str
    steps: list[Step] = field(default_factory=list)
    pending: dict | None = None

    @property
    def tools_used(self) -> list[str]:
        return [s.tool for s in self.steps]


class Agent:
    def __init__(self, conn, backend=None, session_id: str = "web", today: date | None = None,
                 faults: dict | None = None):
        from .planner import LocalPlanner

        self.conn = conn
        self.backend = backend or LocalPlanner()
        self.session_id = session_id
        self.today = today or date.today()
        self.faults = faults or {}
        self.pending: dict | None = None   # 已生成但未确认的任务草案
        self.memory: dict = {}             # 多轮上下文：最近一次计划、每日可用时长
        self.turn = 0
        self.history: list[dict] = []

    # ------------------------------------------------------------------ 主循环
    def chat(self, user_text: str) -> AgentReply:
        self.turn += 1
        ctx = ToolContext(self.conn, self.session_id, self.today, dict(self.faults), self.turn)
        steps: list[Step] = []

        def execute(name: str, args: dict | None) -> dict:
            call_args = dict(args or {})
            if name == "create_task" and self.pending and not call_args.get("confirmation_id"):
                call_args["confirmation_id"] = self.pending["confirmation_id"]
            result = call_tool(name, call_args, ctx)
            steps.append(Step(name, call_args, result, bool(result.get("ok"))))
            if name == "draft_task" and result.get("ok"):
                self.pending = {"confirmation_id": result["confirmation_id"], "draft": result["draft"]}
            if name == "create_task" and result.get("ok"):
                self.pending = None
            if name == "cancel_draft" and result.get("ok"):
                self.pending = None
            return result

        turn_ctx = {
            "user_text": user_text,
            "session_id": self.session_id,
            "pending": self.pending,
            "memory": self.memory,
            "today": self.today,
            "turn": self.turn,
        }
        text: str = self.backend.run(turn_ctx, execute)

        self.history.append({"role": "user", "text": user_text})
        self.history.append({"role": "assistant", "text": text, "tools": [s.tool for s in steps]})
        return AgentReply(text, steps, self.pending)

    # ------------------------------------------------------------------ 轨迹
    def traces(self, limit: int = 50) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM tool_logs WHERE session_id = ? ORDER BY log_id DESC LIMIT ?",
            (self.session_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]
