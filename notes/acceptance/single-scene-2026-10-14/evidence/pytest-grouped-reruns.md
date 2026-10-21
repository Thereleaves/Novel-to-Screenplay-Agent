# pytest 分组重跑证据（13 个全量失败项的归因）

日期：2026-10-14。执行人：C。环境：Windows 11，Python 3.13.14，Novel-C-Acceptance worktree @ 785034e。

## 背景

全量 `pytest -o addopts='' -q -p no:cacheprovider --basetemp=./.pytest-tmp` 两次运行：
- 沙箱内首跑（3m37s）：11 failed, 553 passed, 16 skipped
- 非沙箱复跑（2h56m，机器高负载）：13 failed, 551 passed, 16 skipped

失败集中在 5 个文件、全部为 ERROR（fixture/collection 层）或 FAILED，
堆栈含 `SystemExit(1)`（WorkBuddy 沙箱批量删除防护拦截 pytest 临时目录清理）。

## 分组重跑结果（非沙箱，独立 basetemp）

| 分组 | 命令 | 结果 |
| --- | --- | --- |
| 1 | `pytest tests/integration/test_runtime_single_scene_acceptance.py tests/integration/test_single_scene_claim_and_error_safety.py` | **32 passed** (114s) |
| 2 | `pytest tests/integration/test_single_scene_candidate_mainline.py tests/integration/test_review_acceptance_persistence.py` | **6 passed** (20s) |
| 3 | `pytest tests/test_runtime_openapi_contract.py` | **6 passed** (13s) |
| 单例 | `pytest "tests/integration/test_review_acceptance_persistence.py::test_golden_reviews_persist_and_reopen_scene_two_ready"` | **1 passed** |
| 单例 | `pytest tests/test_runtime_openapi_contract.py::test_resume_keeps_202_status` | **1 passed** |

分组 1+2+3 = 44 passed，完整覆盖两次全量运行的全部 13 个失败项（含参数化）。

## 结论

- 551 + 13 = 564 与 A 的基线（564 passed / 16 skipped）吻合；
- 所有失败项在分组重跑中全部通过；
- 归因：长时间/高负载下的环境性假阳性（Windows 临时目录清理竞争 +
  沙箱删除防护注入 SystemExit 污染测试进程），非代码缺陷；
- 无串扰组合失败；已关闭问题（后台测试串扰等）未复现。
