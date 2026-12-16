# StudyAgent — 基于工具调用的智能学习助理（软件工程实验三）

单 Agent 应用：用自然语言查课程作业、看待办、生成学习计划，并在**用户确认后**创建待办。
所有数据来自真实 SQLite，工具调用轨迹逐条落库，可在页面里回看。

## 1 环境

- Python 3.11+（本机验证：3.14）
- 依赖：`pip install -r requirements.txt`
- 模型：DeepSeek（OpenAI 兼容的 function calling）。没有密钥也能运行，会自动退回本地规划器。

## 2 从零开始

```bash
git clone <仓库地址> StudyAgent
cd StudyAgent

python -m venv .venv
.venv\Scripts\activate           # Windows
# source .venv/bin/activate      # macOS / Linux

pip install -r requirements.txt

copy .env.example .env           # 填入 DEEPSEEK_API_KEY
python seed.py --reset           # 初始化样例数据库（作业 4 条、待办 4 条）

python run.py                    # 打开 http://127.0.0.1:5000
```

命令行版：

```bash
python cli.py                    # 在线模型
python cli.py --local            # 本地规划器（不需要网络）
```

## 3 配置

`.env`（**不要提交**，已在 `.gitignore` 中）：

```
DEEPSEEK_API_KEY=sk-...
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
STUDYAGENT_BACKEND=llm        # llm | local
STUDYAGENT_TODAY=2026-11-06   # 附录 C 的基准日；留空用系统当天
```

## 4 工具

| 工具 | 作用 | 是否写库 |
| --- | --- | --- |
| get_assignments | 按课程/日期区间/状态查作业 | 否 |
| get_tasks | 看待办，可按状态/课程/优先级过滤 | 否 |
| draft_task | 生成待创建草案，返回 confirmation_id | 否（只写 confirmations） |
| create_task | 用户确认后写入待办 | 是 |
| cancel_draft | 用户拒绝时作废草案 | 否 |
| search_materials | （选做）本地资料关键词检索 | 否 |

接口细节见 `docs/工具接口.md`。

## 5 测试

```bash
python -m pytest -q                 # 25 条单元与端到端测试

python eval/run_eval.py --backend local   # 20 条标准用例（离线）
python eval/run_eval.py --backend llm     # 20 条标准用例（真实模型）
```

结果写入 `docs/评估结果.md`（两后端对照）与 `docs/评估结果_*.md`（逐条明细）。

## 6 目录

```
app/            应用代码（agent / tools / planner / llm_backend / db / web）
app/templates/  Web 聊天页与轨迹页
tests/          pytest 用例
eval/           20 条标准评估脚本
docs/           设计说明、工具接口、评估结果、课程资料、实验报告
docs/demo/      演示视频
run.py / cli.py / seed.py
AI_DEV_LOG.md   关键协作记录
```

## 7 访问地址

本机运行：http://127.0.0.1:5000
（如部署到云服务器，把本行替换为公网地址，并在安全组放行对应端口。）

演示视频：[docs/demo/StudyAgent-演示视频.mp4](docs/demo/StudyAgent-演示视频.mp4)（约 4 分钟，含查询、多步骤计划、确认闸门、安全边界、轨迹留痕）

## 8 已知限制

- 本地规划器是规则路由，只覆盖常见说法；复杂表达请用在线模型。
- 计划排期按“每项 1 小时”的粗粒度估算，未按个人效率建模。
- 会话与确认状态存在进程内 + 同库，多进程部署需要外置会话。
- 没有删除、批量修改、他人数据操作能力（有意为之）。
