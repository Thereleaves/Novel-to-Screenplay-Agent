# 单场景验收后端（test-only）启动指南

成员 C 交付物（对照 `C_D_ACCEPTANCE_GUIDE_2026-10-14.md` §4 C1 与
`D_PR42_FIX_RECEIPT_2026-10-16.md`「C 需要交付什么」）。
真实 FastAPI app + 真实后台执行链 + 真实 SQLite/文件发布，Provider 为 fake。
小说、结构和模型输出为固定测试样例；已完成/失败结果在播种阶段生成，
不等于经过浏览器实时执行。实时演示使用 `run:acc:review`。

## 环境

- Python 3.13（与 CI 对齐；验证版本 3.13.14）
- 依赖安装（仓库根目录，隔离 venv）：

```bash
python -m venv .venv-acceptance
./.venv-acceptance/Scripts/python.exe -m pip install -e '.[dev]'
```

也可用任何已装好 `pip install -e '.[dev]'` 的 Python 3.11+。
Linux/macOS 的虚拟环境解释器路径为 `.venv-acceptance/bin/python`。

## 启动（multi profile，D 联调用）

```bash
python -m tests.acceptance.server --profile multi --port 8000
```

必须从仓库根目录运行（`python -m tests.acceptance.server`）。启动即完成全部
种子（6 个 run、2 个项目，终态种子调用真实执行/发布函数），stdout 打印
7 个 D 环境变量的值，`<workdir>/seed.json` 保存完整清单（含 code_sha 与
Provider 调用上限）。

**重启语义**：默认每次启动生成全新 workdir，固定 ID 在独立数据库中复用。
对同一 `--workdir` 重启
则直接复用已有种子与结果（不重新 seed、不清空）——显式 `--reseed` 才生成新
种子。D01 seed 被消费后，复跑方法：换新启动（新 workdir）或 `--reseed`。
复用目录必须保持 profile 一致，single 模式还需保持 scenario 一致；数据库或
产物目录缺失、目录迁移、存在残留文件却没有 seed.json 时拒绝启动，不覆盖旧数据。
`--reseed` 总是创建新的自动命名目录，即使同时传入 `--workdir` 也不会清空旧目录。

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
- 自动释放：启动时加 `--slow-seconds 20`，从首次 Provider 调用开始计时
- 停止：Ctrl+C（先释放闸门，再 drain 后台任务；停止不删数据）
- 重新播种：新启动（新 workdir）或 `--reseed`（旧结果保留在旧 workdir）

`GET /api/_acceptance/info`（multi）：`d01_job_active` / `d01_released` /
`provider_logical_calls` / 全部种子 run 清单。
计数是当前服务进程的运行时调用总数，不含播种；单独执行 D01 应为 1，
再执行 review run 会累计到 2，重启计数归零。两个 run 共用一次性闸门；
需要再次展示慢任务时使用新服务和新 workdir，不在同一实例重复计时。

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
  artifacts，固定 ID）；`--workdir` 固定目录复跑。
- 启动器将 `DEEPSEEK_API_KEY` 设为空、禁用 dotenv 加载并替换生产 Provider 工厂——即使机器配置
  真实密钥也不会发出真实模型请求。
- COMPLETED/FAILED/nullvalidation 种子在 seed 阶段经真实
  accept → execute_single_scene → publish_candidate 链产生（非手工伪造状态），
  validation=null 通过受控移除 `validated_by` 关联实现（D05 语义）。

## 停止与结果保留

- `Ctrl+C` 优雅停止：先停 HTTP，释放 multi 闸门，再等待后台任务收尾
  （`--drain-timeout`，默认 30 秒）。超时会警告并以非零退出码退出，不能记作正常完成。
  强制结束或超时可能留下 RUNNING；保留该目录用于诊断，以新目录重跑，勿将其当成功案例。
- 同 `--workdir` 重启保留全部历史结果；彻底清理手动删除对应 `.run/<dir>`。

## 给 D 的对接说明

- 前端 `/api` 代理默认 `http://localhost:8000`；同机联调用默认端口。跨机时
  `ACCEPTANCE_API_URL` 预检地址与 Vite 代理必须同步（见 D 回执）。
- `_acceptance/*` 是测试专用端点，生产客户端不得依赖。
- 报告问题请附 `run_id` + 请求时间 + 请求/响应体；seed.json 有 `code_sha`。

## A 接手后的真实浏览器验收

先启动全新的 multi 服务，不加自动释放参数，再在 `apps/web` 下运行：

```bash
ACCEPTANCE_PROJECT_ID=proj_acc \
ACCEPTANCE_RUN_ID=run:acc:pending \
ACCEPTANCE_COMPLETED_RUN_ID=run:acc:completed \
ACCEPTANCE_FAILED_RUN_ID=run:acc:failed \
ACCEPTANCE_NULL_VALIDATION_RUN_ID=run:acc:nullvalidation \
ACCEPTANCE_SECOND_PROJECT_ID=proj_acc_second \
ACCEPTANCE_SECOND_RUN_ID=run:acc2:completed \
ACCEPTANCE_REVIEW_RUN_ID=run:acc:review \
npm run e2e:acceptance
```

D01–D06 验证原有场景，A07 使用真实浏览器确认待复核台词、resume、释放测试
闸门、等待发布、查看三类结果并刷新比对。无 `page.route` 业务响应替换。
D01 在证明 RUNNING 后释放并等待完成，避免和 A07 同项目同时发布；本套验收
不证明同项目并发生成可用。已观察到并发争用版本导致安全失败，见 A 的 PR43 审计记录。
漏配环境或后端不可达会 skip/BLOCKED，不是 PASS。每轮均需全新种子。
成功的三类产物 JSON、截图和请求记录位于 Playwright 报告附件中。
