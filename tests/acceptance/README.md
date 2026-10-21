# 单场景验收后端（test-only）启动指南

成员 C 交付物（对照 `C_D_ACCEPTANCE_GUIDE_2026-10-14.md` §4 C1）。
真实 FastAPI app + 真实后台执行链 + 真实 SQLite/文件发布，仅 Provider 为 fake。

## 环境

- Python 3.13（与 CI 对齐；验证版本 3.13.14）
- 依赖安装（仓库根目录，隔离 venv）：

```bash
python -m venv .venv-acceptance
./.venv-acceptance/Scripts/python.exe -m pip install -e '.[dev]'
```

也可用任何已装好 `pip install -e '.[dev]'` 的 Python 3.11+。

## 启动

```bash
# 成功场景（默认）
python -m tests.acceptance.server --scenario success --port 8000

# 慢速场景（Provider 阻塞 20 秒，供 D 捕捉"运行中"页面与重复 resume 409）
python -m tests.acceptance.server --scenario slow --slow-seconds 20 --port 8000

# Provider 故障场景
python -m tests.acceptance.server --scenario failure --port 8000

# 伪造台词（QUOTE 不保真）场景
python -m tests.acceptance.server --scenario bad_quote --port 8000
```

必须从仓库根目录运行（`python -m tests.acceptance.server`），模块导入依赖 cwd。

## 隔离保证

- 每次启动自动创建全新隔离目录 `tests/acceptance/.run/<时间戳>-<随机>/`，
  包含独立 SQLite（`acceptance.db`）与产物目录（`artifacts/`）。
  用 `--workdir <path>` 固定目录（复跑同一实例时保留旧结果）。
- 启动器主动清除 `DEEPSEEK_API_KEY` 环境变量并把生产 Provider 工厂替换为
  test-only fake——即使开发者机器配置了真实密钥也不会发出真实模型请求。
- `--reseed` 或每次新启动都生成全新目录与全新 ID；不删任何旧数据，
  重启不会静默清空已有测试结果。

## 种子清单（seed.json）

启动后写入 `<workdir>/seed.json`，并在 stdout 打印摘要：

| 字段 | 值 |
| --- | --- |
| project_id | `proj_acc_demo`（target_format=short_drama） |
| run_id | `run:acc_demo:0001` |
| source_id | `source:proj_acc_demo:001` |
| scene_id | `scene:proj_acc_demo:0001` |
| structure_artifact_id | `structure:proj_acc_demo:v1` |
| review_id | `line:scene:proj_acc_demo:0001:0002` |
| expected_speaker_id | `char:proj_acc_demo:0002`（苏晚） |
| 可改派角色 | `char:proj_acc_demo:0001`（林澈）、`char:proj_acc_demo:0002` |
| 旁白/内心线 | `...:0003`（NARRATOR）、`...:0004`（INNER_VOICE），不进角色本 |

种子 run 处于 `REVIEW / WAITING_REVIEW`，恰好 1 条 PENDING 台词待复核。

## 一轮验收示例（success 场景）

```bash
BASE=http://127.0.0.1:8000
RUN=run:acc_demo:0001
REVIEW=line:scene:proj_acc_demo:0001:0002

# 1. 读结构快照
curl -s $BASE/api/runs/$RUN/structure

# 2.（可选）验证未处理复核时 resume 被拒
curl -s -X POST $BASE/api/runs/$RUN/resume        # 409 REVIEWS_OUTSTANDING

# 3. 接受复核（确认说话人）
curl -s -X POST $BASE/api/runs/$RUN/reviews/$REVIEW/accept \
  -H "Content-Type: application/json" \
  -d '{"decision_id":"decision:acc:0001","expected_structure_artifact_id":"structure:proj_acc_demo:v1","expected_speaker_id":"char:proj_acc_demo:0002","action":"CONFIRM"}'

# 4. 显式继续生成（202，后台执行）
curl -s -X POST $BASE/api/runs/$RUN/resume

# 5. 轮询结果直至 COMPLETED
curl -s $BASE/api/runs/$RUN/results

# 6. 验收辅助端点：Provider 逻辑调用计数（应始终 <= 1）
curl -s $BASE/api/_acceptance/info
```

## 停止与结果保留

- `Ctrl+C`（或 SIGINT）优雅停止：先停 HTTP，再等待后台任务收尾
  （`--drain-timeout`，默认 30 秒），不会静默丢任务。
- 结果保留在 `<workdir>/` 下；同 `--workdir` 重启可继续读取历史结果。
- 彻底清理：手动删除 `tests/acceptance/.run/` 下对应目录（不影响仓库数据）。

## 给 D 的对接说明

- 前端 `/api` 代理默认指向 `http://localhost:8000`；同机联调直接用默认端口。
- `_acceptance/info` 是测试专用只读端点（运行标识 + `provider_logical_calls`
  + `job_active`），用于把浏览器操作与后台执行关联；生产客户端不得依赖。
- 报告问题请附 `run_id` + 请求时间 + 请求/响应体；服务端日志按 run_id 排查。
