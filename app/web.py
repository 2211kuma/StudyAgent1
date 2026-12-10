"""Flask 聊天界面：只负责收发消息与渲染，业务全在 Agent 与工具层。"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request, session

from . import settings
from .agent import Agent
from .db import init_db
from .llm_backend import build_backend


def _today() -> date:
    if settings.TODAY:
        return date.fromisoformat(settings.TODAY)
    return date.today()


def create_app(db_path: str | Path | None = None) -> Flask:
    app = Flask(__name__)
    app.secret_key = "studyagent-demo-secret"

    conn = init_db(db_path or settings.DB_PATH)
    backend = build_backend()
    agents: dict[str, Agent] = {}
    app.extensions["db"] = conn

    def agent_of(sid: str) -> Agent:
        if sid not in agents:
            agents[sid] = Agent(conn, backend=backend, session_id=sid, today=_today())
        return agents[sid]

    @app.get("/")
    def index():
        return render_template(
            "chat.html",
            backend=backend.name,
            today=_today().isoformat(),
            mode="在线模型" if backend.name == "llm" else "本地规划器",
        )

    @app.post("/chat")
    def chat():
        sid = session.get("sid") or uuid.uuid4().hex[:8]
        session["sid"] = sid
        text = (request.json or {}).get("message", "").strip()
        if not text:
            return jsonify({"reply": "请输入内容", "steps": []}), 400
        reply = agent_of(sid).chat(text)
        return jsonify({
            "reply": reply.text,
            "pending": reply.pending,
            "steps": [
                {"tool": s.tool, "args": s.args, "ok": s.ok,
                 "result": s.result, "error": s.result.get("error")}
                for s in reply.steps
            ],
        })

    @app.get("/trace")
    def trace():
        rows = conn.execute(
            "SELECT * FROM tool_logs ORDER BY log_id DESC LIMIT 100"
        ).fetchall()
        return render_template("trace.html", rows=[dict(r) for r in rows])

    @app.get("/healthz")
    def healthz():
        return jsonify({"ok": True, "backend": backend.name, "today": _today().isoformat(),
                        "time": datetime.now().isoformat(timespec="seconds")})

    return app
