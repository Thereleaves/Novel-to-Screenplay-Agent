# 单场景验收后端（test-only）启动指南

成员 C 交付物（对照 `C_D_ACCEPTANCE_GUIDE_2026-10-14.md` §4 C1 与
`D_PR42_FIX_RECEIPT_2026-10-16.md`「C 需要交付什么」）。
真实 FastAPI app + 真实后台执行链 + 真实 SQLite/文件发布，仅 Provider 为 fake。

## 环境

- Python 3.13（与 CI 对齐；验证版本 3.13.14）
- 依赖安装（仓库根目录，隔离 venv）：

```bash
python -m venv .venv-acceptance
./.venv-acceptance/Scripts/python.exe -m pip install -e '.[dev]'
```

也可用任何已装好 `pip install -e '.[dev]'` 的 Python 3.11+。

## 启动（multi profile，D 联调用）

```bash
python -m tests.acceptance.server --profile multi --port 8000
```

必须从仓库根目录运行（`python -m tests.acceptance.server`）。启动即完成全部
种子（5 个 run、2 个项目、全部走真实 accept/execute/publish 链），stdout 打印
7 个 D 环境变量的值，`<workdir>/seed.json` 保存完整清单（含 code_sha 与
Provider 调用上限）。

**重启语义**：默认每次启动生成全新 workdir/全新 ID。对同一 `--workdir` 重启
则直接复用已有种子与结果（不重新 seed、不清空）——显式 `--reseed` 才生成新
种子。D01 seed 被消费后，复跑方法：换新启动（新 workdir）或 `--reseed`。

## D 的环境变量对照（seed.json 的 d_env 字段）

| 环境变量 | 种子 run | 种子状态 |
| --- | --- | --- |
| `ACCEPTANCE_PROJECT_ID` | proj_acc | 主项目（target_format=short_drama） |
| `ACCEPTANCE_RUN_ID` | run:acc:pending | ADAPT/PENDING，无未决 review；resume 触发受控慢任务 |
| `ACCEPTANCE_COMPLETED_RUN_ID` | run:acc:completed | COMPLETED，三类产物齐全，validation passed |
| `ACCEPTANCE_FAILED_RUN_ID` | run:acc:failed | FAILED/VS1B_PROVIDER_FAILED，无本次产物 |
| `ACCEPTANCE_NULL_VALIDATION_RUN_ID` | run:acc:nullvalidation | COMPLETED，screenplay/rolebook 在，validation=null（results 200） |
| `ACCEPTANCE_SECOND_PROJECT_ID` | proj_acc_second | 第二项目（ID 全独立） |
| `ACCEPTANCE_SECOND_RUN_ID` | run:acc2:completed | 第二项目 COMPLETED |

另有 `run:acc:review`（REVIEW/WAITING_REVIEW，含 PENDING 台词）：供浏览器走
完整 accept → resume 流程（D01 场景若需从复核开始）。

## D01 受控慢任务

`run:acc:pending` 被 resume 后 Provider 阻塞，保持 RUNNING：

- 手动释放：`POST /api/_acceptance/release`（幂等，可重复调用）
- 自动释放：启动时加 `--slow-seconds 20`
- 停止：Ctrl+C（drain 后台任务后退出；停止不删数据）
- 重新播种：新启动（新 workdir）或 `--reseed`（旧结果保留在旧 workdir）

`GET /api/_acceptance/info`（multi）：`d01_job_active` / `d01_released` /
`provider_logical_calls`（应 ≤1）/ 全部种子 run 清单。

## 一轮验收示例（multi）

```bash
BASE=http://127.0.0.1:8000
RUN=run:acc:pending          # D01

curl -s $BASE/api/runs/$RUN/results            # PENDING
curl -s -X POST $BASE/api/runs/$RUN/resume     # 202 RUNNING（慢任务）
curl -s $BASE/api/_acceptance/info             # d01_job_active=true
curl -s -X POST $BASE/api/_acceptance/release  # 释放
curl -s $BASE/api/runs/$RUN/results            # COMPLETED + 三类产物
```

D03/D04/D05 直接 GET `run:acc:completed` / `run:acc2:completed` /
`run:acc:nullvalidation` 的 results；D02 读 `run:acc:failed`（校验 FAILED 展示
与空产物）。完整浏览器步骤见 D 的 `apps/web` 验收脚本。

## single profile（C 矩阵历史口径）

```bash
python -m tests.acceptance.server --profile single --scenario success --port 8000
# scenario ∈ success | slow | failure | bad_quote
```

单 run（`run:acc_demo:0001`，proj_acc_demo）从 REVIEW/WAITING_REVIEW 开始，
`--scenario` 决定 Provider 行为；C_REPORT 2026-10-14 的证据按此口径复现。

## 隔离保证

- 每次全新启动创建 `tests/acceptance/.run/<时间戳>-<随机>/`（独立 SQLite +
  artifacts + 全新 ID）；`--workdir` 固定目录复跑。
- 启动器主动清除 `DEEPSEEK_API_KEY` 并替换生产 Provider 工厂——即使机器配置
  真实密钥也不会发出真实模型请求。
- COMPLETED/FAILED/nullvalidation 种子在 seed 阶段经真实
  accept → execute_single_scene → publish_candidate 链产生（非手工伪造状态），
  validation=null 通过受控移除 `validated_by` 关联实现（D05 语义）。

## 停止与结果保留

- `Ctrl+C` 优雅停止：先停 HTTP，再等待后台任务收尾（`--drain-timeout`，默认
  30 秒），不会静默丢任务。
- 同 `--workdir` 重启保留全部历史结果；彻底清理手动删除对应 `.run/<dir>`。

## 给 D 的对接说明

- 前端 `/api` 代理默认 `http://localhost:8000`；同机联调用默认端口。跨机时
  `ACCEPTANCE_API_URL` 预检地址与 Vite 代理必须同步（见 D 回执）。
- `_acceptance/*` 是测试专用端点，生产客户端不得依赖。
- 报告问题请附 `run_id` + 请求时间 + 请求/响应体；seed.json 有 `code_sha`。
