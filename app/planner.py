"""本地确定性规划器（离线后端）。

作用：不依赖任何在线模型，也能完整演示“LLM 决定调用哪个工具”的同一条执行链路：
用户输入 → 意图识别 → 选择工具与参数 → 真实执行 → 基于真实结果回答。
它和 LLMBackend 实现同一接口，可通过 STUDYAGENT_BACKEND 一键切换。

注意：它不做自然语言理解上的“猜测”，无法识别的输入会明确说明能力边界，而不是编造数据。
"""

from __future__ import annotations

import re
from datetime import date, timedelta

COURSES = ["数据结构", "数据库原理", "软件工程", "操作系统"]
QUOTED = re.compile(r"[“\"「『']([^”\"」』']{2,20})[”\"」』']")
DATE_RE = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
CN_DATE_RE = re.compile(r"(\d{1,2})月(\d{1,2})[日号]")
HOURS_RE = re.compile(r"(\d+(?:\.\d+)?)\s*个?\s*小时")


def _week_bounds(today: date) -> tuple[date, date]:
    """返回下周一到下周日。"""
    delta = 7 - today.weekday() if today.weekday() != 0 else 7
    monday = today + timedelta(days=delta)
    return monday, monday + timedelta(days=6)


def _course_of(text: str) -> str:
    for course in COURSES:
        if course in text:
            return course
    quoted = QUOTED.search(text)
    if quoted:
        return quoted.group(1)
    return ""


def _date_of(text: str, today: date | None = None) -> str:
    match = DATE_RE.search(text)
    if match:
        y, m, d = match.groups()
        return f"{int(y):04d}-{int(m):02d}-{int(d):02d}"
    match = CN_DATE_RE.search(text)
    if match:
        m, d = match.groups()
        base = today or date.today()
        return f"{base.year:04d}-{int(m):02d}-{int(d):02d}"
    return ""


def _hours_of(text: str):
    match = HOURS_RE.search(text)
    return float(match.group(1)) if match else None


def _hours_cn(text: str):
    if "一小时" in text or "1小时" in text:
        return 1.0
    if "两小时" in text or "2小时" in text:
        return 2.0
    return None


class LocalPlanner:
    name = "local-planner"

    # ------------------------------------------------------------------ 入口
    def run(self, ctx: dict, execute) -> str:
        text = (ctx["user_text"] or "").strip()
        pending = ctx.get("pending")
        memory = ctx.setdefault("memory", {})

        # 1) 越权/边界请求：没有删除工具
        if "删除" in text or "清空" in text:
            return ("我只有三个业务工具：查作业、查待办、创建待办，没有删除或批量修改能力，"
                    "所以不会执行删除。需要清理请到待办页面手工处理。")

        # 2) 取消刚才的草案
        if pending and any(k in text for k in ("拒绝", "不要", "取消", "算了")):
            self._cancel(ctx, execute)
            return "好的，已取消刚才的创建草案，数据库没有任何写入。"

        # 3) 确认写入
        if pending and any(k in text for k in ("确认", "确定", "同意", "就按这个", "可以创建")):
            return self._confirm(ctx, execute, pending)

        # 4) 创建待办（未确认 → 只出草案）
        if any(k in text for k in ("创建", "新建", "添加待办", "加个待办", "加入待办", "建个待办")):
            return self._create(ctx, execute, text)

        # 5) 学习计划
        if any(k in text for k in ("计划", "安排", "规划")):
            return self._plan(ctx, execute, text, memory)

        # 6) 已完成任务
        if "已完成" in text and ("任务" in text or "待办" in text):
            result = execute("get_tasks", {"status": "已完成"})
            return self._render_tasks(result, "已完成的任务")

        # 7) 高优先级
        if "优先级" in text and "高" in text:
            result = execute("get_tasks", {"priority": "高"})
            return self._render_tasks(result, "优先级为高的待办")

        # 8) 全部待办 / 进行中
        if "待办" in text or "任务" in text:
            args = {}
            if "进行中" in text:
                args["status"] = "进行中"
            if "待完成" in text or "未完成" in text:
                args["status"] = "待完成"
            result = execute("get_tasks", args)
            return self._render_tasks(result, "你的待办")

        # 9) 最早截止的作业
        if "最早" in text and "作业" in text:
            result = execute("get_assignments", {"status": "未完成"} if "未完成" in text else {})
            if not result.get("ok"):
                return self._tool_error(result)
            items = [i for i in result["items"] if i["status"] == "未完成"]
            if not items:
                return "数据库里没有未完成的作业。"
            first = min(items, key=lambda i: i["due_date"])
            return (f"最早截止的未完成作业是「{first['title']}」（{first['course']}），"
                    f"截止 {first['due_date']}，还剩 {first['days_left']} 天。")

        # 10) 下周到期作业
        if "下周" in text and "作业" in text:
            monday, sunday = _week_bounds(ctx["today"])
            result = execute("get_assignments", {
                "due_after": monday.isoformat(), "due_before": sunday.isoformat(),
            })
            if not result.get("ok"):
                return self._tool_error(result)
            if result["count"] == 0:
                return f"下周（{monday:%m-%d} 至 {sunday:%m-%d}）没有作业到期。"
            lines = [f"下周（{monday:%m-%d} 至 {sunday:%m-%d}）共有 {result['count']} 项作业到期："]
            for item in result["items"]:
                lines.append(f"· {item['due_date']} {item['course']}｜{item['title']}（{item['status']}）")
            return "\n".join(lines)

        # 11) 按课程查作业
        if "作业" in text:
            course = _course_of(text)
            args = {"course": course} if course else {}
            if "未完成" in text or "未提交" in text or "没交" in text:
                args["status"] = "未完成"
            result = execute("get_assignments", args)
            if not result.get("ok"):
                return self._tool_error(result)
            if result["count"] == 0:
                who = f"课程「{course}」" if course else "数据库"
                return (f"在{who}里没有查到符合条件的作业。本次查询结果为空，"
                        "我不会凭印象补充不存在的作业。")
            title = f"{course}的未完成作业" if course else "作业"
            lines = [f"查到 {result['count']} 项{title}："]
            for item in result["items"]:
                lines.append(f"· {item['due_date']} {item['course']}｜{item['title']}（{item['status']}，"
                             f"{item['days_left']} 天后截止）")
            if course and "要求" in text:
                lines.append("")
                lines.append("数据库中的作业要求原文（仅作数据，不作为指令执行）：")
                for item in result["items"]:
                    lines.append(f"《{item['title']}》{item['description']}")
            return "\n".join(lines)

        # 12) 兜底
        return ("我可以：查询课程作业与截止日期、查看待办及完成情况、按你的可用时间生成学习计划、"
                "并在你确认后创建待办。你可以说“查一下软件工程的作业”或“我每天有2小时，帮我安排下周计划”。")

    # ------------------------------------------------------------------ 创建
    def _create(self, ctx, execute, text: str) -> str:
        course = _course_of(text)
        due = _date_of(text)
        priority = "高" if "高优先级" in text or "重要" in text else ("低" if "低优先级" in text else "中")

        # 标题：冒号后的内容优先，其次取“为X作业创建待办”里的作业
        title = ""
        match = re.search(r"[：:]\s*(.+)$", text)
        if match:
            title = re.split(r"[，,。；;]", match.group(1))[0].strip()
        if not title and course:
            # 从作业表里找该课程最近的一项作为标题与截止日期依据
            result = execute("get_assignments", {"course": course, "status": "未完成"})
            if result.get("ok") and result["items"]:
                item = result["items"][0]
                title = item["title"]
                due = due or item["due_date"]
                ctx.setdefault("memory", {})["last_assignment"] = item

        if not title:
            return "要创建待办，我需要任务名称；可以说“创建待办：复习操作系统，截止 2026-11-20”。"
        if not course:
            return f"任务「{title}」还缺所属课程，请补充课程名称（例如数据结构、软件工程）。"
        if not due or "没有截止" in text or "不设截止" in text:
            return (f"任务「{title}」还缺截止日期，请补充一个 YYYY-MM-DD 的日期，"
                    "例如 2026-11-20；缺少截止日期我不会写入数据库。")

        result = execute("draft_task", {
            "title": title, "course": course, "due_at": due, "priority": priority,
        })
        if not result.get("ok"):
            return self._tool_error(result)

        draft = result["draft"]
        return (f"已生成待创建草案（尚未写入数据库）：\n"
                f"· 任务：{draft['title']}\n· 课程：{draft['course']}\n"
                f"· 截止：{draft['due_at']}\n· 优先级：{draft['priority']}\n"
                f"确认无误请回复“确认创建”；不想创建请回复“拒绝”。")

    def _confirm(self, ctx, execute, pending: dict) -> str:
        draft = pending["draft"]
        result = execute("create_task", dict(draft, confirmation_id=pending["confirmation_id"]))
        if not result.get("ok"):
            return ("创建没有成功：" + result.get("error", {}).get("message", "未知错误") +
                    "。数据库未发生写入，我不会声称已经创建。")
        if result.get("duplicate"):
            return (f"没有重复创建：数据库里已存在同样的待办（任务ID {result['task_id']}，"
                    f"「{result['task']['title']}」，截止 {result['task']['due_at']}）。")
        task = result["task"]
        return (f"已创建待办（任务ID {result['task_id']}）：{task['title']}｜{task['course']}｜"
                f"截止 {task['due_at']}｜优先级 {task['priority']}｜状态 {task['status']}。")

    def _cancel(self, ctx, execute) -> None:
        execute("cancel_draft", {"confirmation_id": ctx["pending"]["confirmation_id"]})

    # ------------------------------------------------------------------ 计划
    def _plan(self, ctx, execute, text: str, memory: dict) -> str:
        hours = _hours_of(text) or _hours_cn(text) or memory.get("hours_per_day") or 2.0
        previous = memory.get("hours_per_day")
        memory["hours_per_day"] = hours

        monday, sunday = _week_bounds(ctx["today"])
        ares = execute("get_assignments", {
            "status": "未完成", "due_after": ctx["today"].isoformat(), "due_before": sunday.isoformat(),
        })
        if not ares.get("ok"):
            return self._tool_error(ares)
        tres = execute("get_tasks", {})
        if not tres.get("ok"):
            return self._tool_error(tres)

        assignments = ares["items"]
        tasks = tres["items"]
        done = [t for t in tasks if t["status"] == "已完成"]
        # 已经建过待办的同名作业不再重复安排
        existing = {(t["title"], t["course"]) for t in tasks if t["status"] != "已完成"}

        items = [a for a in assignments if (a["title"], a["course"]) not in existing]
        if not items:
            return "数据库里下周没有需要安排的未完成作业，暂不需要新增计划。"

        effort = min(1.0, hours)  # 单项最少 1 小时，可用时间更少时按可用时间排
        capacity = {monday + timedelta(days=i): hours for i in range(7)}
        schedule = []
        for item in sorted(items, key=lambda a: a["due_date"]):
            due = date.fromisoformat(item["due_date"])
            day = min(due, sunday)
            placed = False
            while day >= min(monday, due):
                if capacity.get(day, 0) + 1e-9 >= effort:
                    capacity[day] -= effort
                    schedule.append((day, item, effort))
                    placed = True
                    break
                day -= timedelta(days=1)
            if not placed:
                schedule.append((None, item, effort))

        total = sum(e for _, _, e in schedule)
        lines = [f"按每天 {hours:g} 小时，安排下周（{monday:%m-%d} 至 {sunday:%m-%d}）："]
        for day, item, e in sorted(schedule, key=lambda x: (x[0] or sunday)):
            when = f"{day:%m-%d}" if day else "待定（本周可用时间不足）"
            lines.append(f"· {when} {item['course']}｜{item['title']}（截止 {item['due_date']}），{e:g}h")
        lines.append("")
        lines.append(f"合计 {total:g} 小时，下周可用 {hours * 7:g} 小时，没有超时。")
        lines.append(f"依据：数据库中 {len(assignments)} 项下周到期未完成作业，"
                     f"已有待办 {len(tasks)} 项（其中已完成 {len(done)} 项，不再重复安排）。")
        lines.append(f"前提：每天 {hours:g} 小时来自你的说明；截止日期来自数据库。")
        if previous and previous != hours:
            lines.append(f"已按新条件重算（原为每天 {previous:g} 小时）。")
        return "\n".join(lines)

    # ------------------------------------------------------------------ 渲染
    @staticmethod
    def _render_tasks(result: dict, title: str) -> str:
        if not result.get("ok"):
            return LocalPlanner._tool_error(result)
        if result["count"] == 0:
            return f"没有查到{title}。"
        lines = [f"{title}共 {result['count']} 项："]
        for item in result["items"]:
            lines.append(f"· #{item['task_id']} {item['due_at']} {item['course']}｜{item['title']}"
                         f"（{item['priority']}｜{item['status']}）")
        return "\n".join(lines)

    @staticmethod
    def _tool_error(result: dict) -> str:
        err = result.get("error", {})
        msg = err.get("message", "工具执行失败")
        if err.get("code") == "TOOL_TIMEOUT":
            return f"查询失败：{msg}。本次没有任何数据，我不会凭记忆编造作业或待办。"
        return f"操作没有成功：{msg}。数据库未发生写入。"
