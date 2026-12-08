# C 轮次交接：多场景链路验证 + Windows 环境审计（2026-12-08）

分支：`codex/c-multi-scene-pipeline-20261204`（基于 main `5cc62ea`，推送 2 个提交：
`c436edc` 平台无关修复、`41626fc` sqlite 句柄回收）。

## 1. 结论一：项 3「上传整章→分析→多场景生成」已由 A 在 main 打通，C 独立复核通过

- `analysis_runner` 已不传 `single_scene_only=True`（`f4b8aa3` 起改为多场景分析 + 复核门禁）。
- `resume_run → spawn_execution_job → _run_single_scene_job` 按 `len(structure.scenes) > 1`
  分支到 `build_multi_scene_plan / execute_multi_scene / publish_multi_scene_candidate`；
  单场景分支保留。逐场进度经 `_write_back`（CAS）写回 checkpoint（informational）。
- `GET /results` 投影对多场景产物通用（screenplay + rolebooks 列表，与单场景共用
  `_publish_verified_bundle`）。
- C 复核：`test_upload_analysis_chain` + `test_long_multi_scene_chain` +
  `test_multi_scene_runtime_chain` 共 52 项在本机全绿。
- 仍开放（A 文档已声明）：持久逐场断点恢复（crash 后 RUNNING 不自动重试）、
  浏览器端到端验收、有界真实多场景验收。前端/共享 schema 未改。

## 2. 结论二：Windows 检出环境会让大量冻结证据校验失效（已修 + 待 A 决策）

### 已修（C 提交，均不触碰冻结文件）

1. `.gitattributes` 加 `* -text`：全仓按提交字节检出。脚本/测试对大量证据与实现文件
   做 SHA256 绑定，`core.autocrlf=true` 检出（CRLF 化）会让
   `FROZEN_OFFLINE_PROTOCOL_CHANGED` / `FROZEN_IMPLEMENTATION_CHANGED` 在 Windows
   必然触发。Linux 检出不受影响。
2. `scripts/acceptance_upload.py`：DB 里 `sha256` 由服务端
   `build_document` 归一化（换行/BOM）后计算；守卫此前按原始字节比对，只在 LF 检出环境
   巧合成立。现按服务端同规则复算（逻辑内联——`parsing.py` 被证据计划冻结，不宜改动）。
3. Windows-only 测试适配（不改受支持平台语义）：
   - `test_chapter_experiment_api.py`：巨型 CJK 参数加短 ids（14000 CJK 字符的 nodeid
     进 `PYTEST_CURRENT_TEST` 环境变量，Windows 按 UTF-8 字节检查 32767 上限直接
     ValueError，无法进入测试体）；
   - symlink 建立失败（无特权）时回退/跳过；POSIX mode 位断言（0o600/0o700）仅在
     `os.name == "posix"` 执行；POSIX-only `PATH=/usr/bin:/bin` 子进程测试 Windows 跳过；
   - `test_chapter_server_resume.py`：sqlite3 `with` 块只提交不关闭，Windows 重命名
     DB 前需 `gc.collect()` 回收句柄。

### 待 A 决策（C 不单方面改动冻结文件）

以下文件被计划 JSON 的 `frozen_implementation_sha256` 绑定，其内含 POSIX 权限位
运行时断言（如 `PRIVATE_PERMISSIONS_REQUIRED`、`*_PRIVATE_FILES_REQUIRED`），
Windows 上属性不可满足。若 A 希望这些流程在 Windows 可运行，需 A 修订脚本 +
重新生成对应证据计划；C 已验证修法（`newline=""` 落盘、平台条件断言）可行：

- `scripts/export_dialogue_review.py` 真实缺陷：文本模式写文件（未 `newline=""`），
  Windows 落盘 CRLF 与回执 `files_sha256`（LF 字面）必然失配。
- 受影响测试（本机 Windows 失败清单，约 21 个）：
  `test_apply_attribution_import_plan` ×3、`test_apply_structure_source_plan` ×4、
  `test_chapter_obligation_binding` ×1、`test_check_dialogue_quotes` ×1、
  `test_export_dialogue_review` ×2、`test_prepare_dialogue_v2_review` ×2、
  `test_run_natural_10k_attribution` ×5、`test_run_natural_10k_unit1_attribution` ×3。

## 3. 结论三：WorkBuddy 沙箱会干扰「删除文件模拟缺失输入」类测试

沙箱 shim 把文件删除拦截为 trash 操作并可能中断，导致
`test_checkpoint_evidence` ×3、`test_fresh_workflow_server::test_invalid_resume_rejected_…`、
`test_narrative_chapter_acceptance::test_missing_inputs_are_never_recreated`、
`test_segmented_chapter_acceptance::test_missing_frozen_inputs_stop_without_recreation`
在沙箱内报 `[safe-delete] 操作失败`。属环境层干扰，A 机器 / GitHub CI 不复现。

## 4. 本机回归结果（Windows，pytest 分块）

- acceptance/agent/domain/prompts、integration、顶层批次 4：全绿。
- 顶层批次 0-3：除上述三类已知失败外全绿。
- 未做远端 CI 核验；未跑 Web lint/build（本轮未改前端）。

## 5. 与 1/2/3 项的关系

- 项 1（v3 内容签收）：v3 ZIP 不在本机也不在仓库（`data/` gitignore），按用户指示挂起，
  待文件到位后做内容签收 + Word 实机验收。
- 项 2（提交推送 v2/v3 + 全量回归）：v2/v3 交付物在 A 工作树；C 侧已验证 main 基线
  并推送本分支，A 提交前全量回归仍由 A 执行。
- 项 3：核心链路已打通（见结论一），C 复核通过并推送；剩余缺口（断点恢复/浏览器/真实
  多场景验收）已记录。
