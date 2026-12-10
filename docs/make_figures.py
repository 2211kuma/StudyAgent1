"""生成报告与 PPT 用的两张示意图。"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)


def box(ax, x, y, w, h, text, color="#eef3ff", edge="#2f6feb", size=11):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03",
                                linewidth=1.2, edgecolor=edge, facecolor=color))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color="#1f2328")


def arrow(ax, xy1, xy2):
    ax.add_patch(FancyArrowPatch(xy1, xy2, arrowstyle="-|>", mutation_scale=12,
                                 linewidth=1.1, color="#6b7280"))


def architecture():
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6)
    ax.axis("off")

    box(ax, 0.4, 4.6, 2.3, 0.9, "用户\n（Web 聊天页 / CLI）", "#f3f4f6", "#9ca3af")
    box(ax, 3.4, 4.6, 2.6, 0.9, "Agent 内核\n会话·轮次·确认状态")
    box(ax, 6.8, 4.6, 2.8, 0.9, "后端（可插拔）\nLLMBackend / LocalPlanner", "#fff7e6", "#d48806")

    box(ax, 1.0, 3.0, 2.6, 0.9, "工具注册表\n参数校验 · 错误码", "#eef3ff")
    box(ax, 4.4, 3.0, 2.6, 0.9, "业务工具\nget_assignments / get_tasks", "#eef3ff")
    box(ax, 7.6, 3.0, 2.2, 0.9, "安全闸门\ndraft → 确认 → create", "#fdecec", "#d4380d")

    box(ax, 1.0, 1.4, 3.0, 0.9, "SQLite\nassignments / tasks", "#eef7ee", "#389e0d")
    box(ax, 4.6, 1.4, 2.4, 0.9, "确认表\nconfirmations", "#eef7ee", "#389e0d")
    box(ax, 7.4, 1.4, 2.4, 0.9, "轨迹表\ntool_logs", "#eef7ee", "#389e0d")

    arrow(ax, (2.7, 5.05), (3.4, 5.05))
    arrow(ax, (4.7, 4.6), (4.7, 3.9))
    arrow(ax, (6.0, 5.05), (6.8, 5.05))
    arrow(ax, (8.2, 4.6), (8.7, 3.9))
    arrow(ax, (8.7, 3.0), (8.7, 2.3))
    arrow(ax, (5.7, 3.0), (5.7, 2.3))
    arrow(ax, (2.5, 3.0), (2.5, 2.3))
    arrow(ax, (3.6, 3.45), (4.4, 3.45))

    ax.text(5.0, 0.75, "每一次工具调用都写 tool_logs：会话、轮次、参数、结果、错误码、耗时",
            ha="center", fontsize=10, color="#6b7280")
    fig.tight_layout()
    fig.savefig(OUT / "fig1_architecture.png", bbox_inches="tight")
    plt.close(fig)


def confirmation_flow():
    fig, ax = plt.subplots(figsize=(9.4, 2.9), dpi=200)
    ax.set_xlim(0, 10)
    ax.set_ylim(0.25, 3.0)
    ax.axis("off")

    box(ax, 0.2, 1.7, 2.0, 0.85, "用户提出\n“创建待办”", "#f3f4f6", "#9ca3af")
    box(ax, 2.75, 1.7, 2.2, 0.85, "draft_task\n生成草案+编号", "#fff7e6", "#d48806")
    box(ax, 5.45, 1.7, 1.9, 0.85, "用户确认？", "#eef3ff")
    box(ax, 7.9, 1.7, 1.9, 0.85, "create_task\n写入数据库", "#eef7ee", "#389e0d")
    box(ax, 5.45, 0.35, 1.9, 0.8, "cancel_draft\n编号作废", "#fdecec", "#d4380d")

    arrow(ax, (2.2, 2.12), (2.75, 2.12))
    arrow(ax, (4.95, 2.12), (5.45, 2.12))
    arrow(ax, (7.35, 2.12), (7.9, 2.12))
    arrow(ax, (6.4, 1.7), (6.4, 1.15))

    ax.text(5.0, 2.86, "没有 confirmation_id → CONFIRMATION_REQUIRED；参数与草案不一致 → CONFIRMATION_MISMATCH",
            ha="center", fontsize=9, color="#d4380d")
    ax.text(7.62, 2.34, "同意", ha="center", fontsize=9, color="#389e0d")
    ax.text(6.58, 1.42, "拒绝", ha="left", fontsize=9, color="#d4380d")
    fig.tight_layout()
    fig.savefig(OUT / "fig2_confirmation.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    architecture()
    confirmation_flow()
    print("已生成", [p.name for p in OUT.glob("*.png")])
