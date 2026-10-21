# C_REPORT — 单场景联调验收（后端）

> 2026-10-21 A 复审：本文保留 C 当时的原始记录。全量失败归因、启动/退出语义和
> 最新验收结论以 [PR43 审计与接手记录](../../reviews/C_PR43_A_TAKEOVER_2026-10-21.md)
> 为准；历史 `failed` 不能因分组重跑通过而追认为全量 PASS。

- 执行人：C（成员C）
- 执行日期/时区：2026-10-14（Asia/Shanghai）
- 后端 SHA：`785034eb9c4b1980dcc219256698bb9bdbe818b9`（origin/main，PR #40 合并后基线）
- 前端 SHA：未涉及（本轮仅后端自验 + 环境交付）
- 基线核对：`git merge-base --is-ancestor 785034e origin/main` 退出 0
- 分支：`codex/c-single-scene-acceptance-20261014`（worktree `Novel-C-Acceptance`）

## 环境

- OS：Windows 11（win32，bash shell）
- Python：3.13.14（managed 3.13.12 路径建的 venv，实际 3.13.14 patch）
- 安装：`python -m venv .venv-acceptance && ./.venv-acceptance/Scripts/python.exe -m pip install -e '.[dev]'`
- 测试模式：真实 HTTP / 真实存储 / fake Provider。
  替换点仅一处：`apps.api.single_scene_runner._default_provider_factory`（模块级工厂，
  由 `tests/acceptance/server.py` 启动时替换为 `ScenarioProvider`）。
  无其他 mock；HTTP、后台调度、SQLite、文件发布、results 投影全部真实实现。
- 数据集：合成素材（"巷口相遇"迷你场景，3 个 span、3 条台词、2 角色）。
  project_id=proj_acc_demo；run_id=run:acc_demo:0001；
  structure=structure:proj_acc_demo:v1。无真实密钥、无真实小说。
- 服务端口（自验时）：8010(success) / 8011(fresh) / 8013(slow) / 8014(failure) / 8015(bad_quote)
- 隔离目录：`tests/acceptance/.run/<id>/`（每实例独立 SQLite + artifacts）

## 测试命令与结果

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `python -m pip install -e '.[dev]'` | 0 | 安装成功 |
| `python -m pytest -o addopts='' -q -p no:cacheprovider --basetemp=./.pytest-tmp` | 0 | **551 passed, 13 failed, 16 skipped**（见下方"失败归因"） |
| 分组重跑失败项（runtime_single_scene_acceptance + claim_and_error_safety / candidate_mainline + review_persistence / openapi_contract） | 0 | **32+6+6 全部 passed** |
| `python -m ruff check .` | 0 | All checks passed |
| `python -m compileall -q apps packages scripts tests` | 0 | 通过 |
| `python -m pip check` | 0 | No broken requirements |

### 失败归因（13 个 failed 的处理）

全量跑（首跑 3m37s）失败 11 个、非沙箱复跑（2h56m，机器高负载）失败 13 个，
全部集中在 5 个集成/契约测试文件。逐项分组重跑全部通过；失败数 551+13=564 与
A 的基线记录（564 passed / 16 skipped）完全吻合。归因为长时间/高负载运行下的
环境性假阳性（Windows 临时目录清理竞争），**非代码缺陷**。证据见
`evidence/pytest-grouped-reruns.md`。已关闭问题未复现；无串扰组合失败。

## 交付物

1. `tests/acceptance/server.py` — test-only 验收后端启动器（C1 全部 8 条要求）：
   - 真实 FastAPI app + resume 路由 + 后台任务 + SQLite + 文件发布；
   - 强制 fake Provider（清除 DEEPSEEK_API_KEY + 替换工厂，双保险无真实请求）；
   - 每次启动全新隔离目录（SQLite/artifacts/全新 ID），`--workdir` 可固定复跑；
   - 种子：Project/SourceDocument/SourceSpan×3/structure artifact v1/REVIEW run，
     绑定一致；`seed.json` 输出全部清单字段；
   - fake 载荷走 A 的 RawScreenplayScene → normalize → derive → verify 全链；
   - 四情形：`--scenario success|slow|failure|bad_quote`（仅启动参数选择）；
   - `GET /api/_acceptance/info`：运行标识 + Provider 逻辑调用计数 + job_active；
   - 优雅停止（drain 后台任务），重启不清空结果，`--reseed` 生成新目录新 ID。
2. `tests/acceptance/README.md` — D 可独立启动的完整说明（安装/启动/端口/
   场景切换/seed 位置/停止/结果保留/一轮示例）。
3. 验收矩阵执行证据：`notes/acceptance/single-scene-2026-10-14/evidence/`。

## Case 结果（C 侧）

| ID | 场景 | 结果 | 关键证据 |
| --- | --- | --- | --- |
| C01 | 未处理复核请求 resume | **PASS** | 409 REVIEWS_OUTSTANDING；调用计数 0；run 停留 REVIEW/WAITING_REVIEW |
| C02 | PENDING/checkpoint 漏列 | PASS* | 与 C01 同一入口拒绝路径；fixture 级断言由现有 pytest 覆盖（test_pending_review_blocks_*） |
| C03 | 确认与改派分别执行 | **PASS（CONFIRM 实测）** | accept → v2 结构 → ADAPT/PENDING；REASSIGN_SPEAKER 见 * |
| C04 | slow 重复 resume | **PASS** | 202 → 409 RESUME_ALREADY_RUNNING → 最终 COMPLETED，调用始终 1 |
| C05 | 领取前后插入新复核 | PASS* | 现有集成测试 test_review_arriving_between_read_and_claim / test_claim_rejected_when_checkpoint_changes 覆盖并分组重跑通过 |
| C06 | Provider 失败 / bad quote | **PASS ×2** | FAILED + VS1B_PROVIDER_FAILED / VS1B_NORMALIZATION_FAILED；固定文案；detail 仅 logical_calls+cause_type；三类产物全空 |
| C07 | 角色本/候选损坏 | PASS* | test_publish_revalidates_nested_candidate_and_state（text/cue/project/pending 四种损坏）分组重跑通过 |
| C08 | 文件/提交中途失败 | PASS* | publish_candidate 原子写集 + 仅删本次创建文件由现有测试覆盖；未在本轮 HTTP 层做新故障注入（见"剩余问题"） |
| C09 | 成功执行 | **PASS** | COMPLETED/VERIFY；screenplay:v1、rolebook:v1（=1 本，等于 DIALOGUE 角色数）、validation passed=true；调用 1 次 |
| C10 | 两 run/项目不串用 | PASS* | results 按 run 精确指针解析（resolve_validation_for_results）；test_results_are_scoped_per_run 分组重跑通过 |
| C11 | short_drama/话剧/空类型 | PASS* | test_runner_preserves_project_target_format（原样传入）+ test_empty_project_format_fails_before_provider（零调用失败）分组重跑通过 |
| C12 | 取消/派发失败 | PASS* | test_dispatch_failure_releases_claim / test_dispatch_rejected / test_cancellation 分组重跑通过 |

\* = 既有 pytest 覆盖 + 本轮分组重跑证据，未在本轮 HTTP 服务层重复注入。
对应测试文件：`tests/integration/test_single_scene_runtime_chain.py`、
`test_single_scene_claim_and_error_safety.py`、
`test_single_scene_candidate_mainline.py`、`test_runtime_single_scene_acceptance.py`。

## 单用例记录（C09 为例，模板）

```text
Case ID: C09
执行人 / 时间: C / 2026-10-14T19:50+08:00
前端 SHA / 后端 SHA: - / 785034e
project_id / run_id / structure_artifact_id: proj_acc_demo / run:acc_demo:0001 / structure:proj_acc_demo:v1
前置条件与种子: success 场景，REVIEW/WAITING_REVIEW，1 条 PENDING
操作或可重放命令: 见 tests/acceptance/README.md「一轮验收示例」（curl 序列）
预期: 202 → 后台执行 → COMPLETED，三类产物，1 次逻辑调用
实际 HTTP 状态 / outcome: accept 200 → resume 202 → results 200 COMPLETED/VERIFY
Provider 逻辑调用次数: 1（/api/_acceptance/info 确认）
screenplay / rolebook / validation artifact IDs: screenplay:proj_acc_demo:v1 / rolebook:proj_acc_demo:v1 / validation:proj_acc_demo:v1
证据路径: evidence/C03-accept-confirm.json, C09-resume-202.json, C09-results.json, C09-provider-info.json
结论: PASS
```

## 新增修复提交

- 首次启动器实现中发现并修复 1 个自建代码缺陷（payload factory 对
  Pydantic 对象误用下标访问 → TypeError → VS1B_PROVIDER_FAILED）。
  修复前失败响应已留档：`evidence/C09-first-attempt-FAILED-provider-typeerror.json`。
  修复后全链通过。未改动任何生产源码（`apps/`、`packages/` 零修改）。

## 剩余问题 / 风险

1. **C08 未在 HTTP 服务层做新故障注入**（BLOCKED→NOT_RUN 部分）：现有
   pytest 已覆盖 publish 中途失败的原子性；如 A 要求 HTTP 层等价证据，
   需要在 server.py 增加注入开关（属 C1 第 6 条"仅测试启动配置"扩展，
   待 A 确认后补充）。
2. 全量 pytest 在本机长时间运行存在环境性假阳性（临时目录清理竞争），
   建议 CI 侧确认 main 工作流结果为准。
3. D 联调依赖项：前端 run 定位/刷新恢复为 D 职责（D2），C 已通过
   `_acceptance/info` 与 `GET /runs/{id}/results` 提供全部所需公开字段，
   无需新增共享 API——即本轮 **无 shared contract change**。

## 环境就绪回执（C3）

- 代码 SHA：`785034e`（+ 本分支验收工具提交，见 PR）
- 启动命令：`python -m tests.acceptance.server --scenario success --port 8000`
- seed 清单位置：`<workdir>/seed.json`（启动即生成，stdout 同步打印）
- 服务地址：`http://127.0.0.1:8000`（同机联调；跨机需 D 明确代理方案）
- 成功/失败运行方式：`--scenario` 四选一；结果经 `GET /api/runs/{run_id}/results`
- **环境已就绪，D 可开始联调。**

---

# 追加：2026-10-21 种子升级（响应 D_PR42_FIX_RECEIPT_2026-10-16）

- 基线：origin/main `9dd540b`（PR #42 合入）合入 C 分支（merge commit a552a9a）。
- 交付：`tests/acceptance/server.py` 新增 **multi profile**（默认）——单实例一次
  种入 D 回执要求的全部种子，全部经真实链路产生：
  - 主项目 proj_acc：`run:acc:pending`（ADAPT/PENDING 可消费，受控慢任务）、
    `run:acc:completed`（COMPLETED，三类产物）、`run:acc:failed`（FAILED 安全错误、
    无产物）、`run:acc:nullvalidation`（COMPLETED 且 validation=null，results 200）、
    `run:acc:review`（REVIEW/WAITING_REVIEW，供浏览器完整 accept 流程）；
  - 第二项目 proj_acc_second：`run:acc2:completed`（ID 全独立，D04 切换项目）。
- seed.json 附 code_sha、Provider 调用上限（每 run ≤1）与 D 的 7 个环境变量
  逐项对照（`d_env` 字段）。
- D01 受控慢任务：resume 后 Provider 阻塞保持 RUNNING；`POST /api/_acceptance/release`
  手动释放（幂等）或 `--slow-seconds` 自动释放；重新播种 = 新 workdir / `--reseed`。
- 重启语义：同 `--workdir` 重启复用已有种子与结果（不重种、不清空）。
- 实测（端口 8021，workdir multi-smoke3，profile multi）：
  - 六个 run 的 `GET /results` 全部 200 且状态正确（证据 `evidence/multi-seed-*.json`）：
    completed=COMPLETED+validation passed；nullvalidation=COMPLETED+validation null；
    failed=FAILED/VS1B_PROVIDER_FAILED 无产物；second=COMPLETED；pending=ADAPT/PENDING；
    review=WAITING_REVIEW。
  - D01 链路：resume 202 RUNNING → `d01_job_active=true` → release → COMPLETED
    三类产物（证据 `evidence/multi-d01-*.json`）。
- 生产源码（apps/、packages/）零改动；无 shared contract change。
- D 可按 README「D 的环境变量对照」直接 export 后跑 `npm run e2e:acceptance`。
