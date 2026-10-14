# C 单场景执行修复说明与验收交接

日期：2026-10-14。执行人：A，按用户要求代 C 修复。接收人：C、D。
修复基线为 PR #40 的 `52d6d14`，已包含 main@dea2f44 和 PR #41。

本轮修复审计确认的三项问题：HTTP 测试后台线程串扰、发布校验不完整、项目剧本类型
被硬编码覆盖。修复继续纳入原 PR #40，不另建重复的生产执行链。

## 修复内容

### 后台任务不再跨测试污染环境

原 `test_resume_returns_202_when_adapt_pending` 启动真实线程却不等待结束；
后续使用同一 run_id 的 OpenAPI 测试被注册表拒绝，返回 409。

该纯 HTTP 用例现在显式屏蔽派发，只检查领取响应。共享 `runtime_env` 在释放数据库
和恢复配置前等待后台任务结束；超时明确使测试失败。生产派发仍由注入 fake Provider
的完整链路测试覆盖，不通过放宽 202 断言或跳过测试规避问题。

### 发布前重新校验完整候选及状态

原检查只核对绑定字段、角色 ID 集合和报告 passed，无法发现角色本台词在 A 校验后被改动。
现在先将候选与状态序列化为普通数据，再用 A 的 `SingleSceneExecutionResult`
重新解析 READY_TO_PUBLISH 契约，复用嵌套候选、角色本确定性一致性与状态门禁。
写文件和提交结果使用校验后的独立副本，避免继续引用调用方可变对象。

角色本台词、cue、项目归属被破坏，或状态重新出现待复核/已完成标记时，发布被拒绝。
错误通过 C 的固定安全消息收尾，不留下新产物文件、索引或结果指针。
适配校验中的 logical_calls=1 只表达 READY_TO_PUBLISH 所要求的形态，不增加模型调用
或计费记录；真实调用计数仍由 A 执行入口负责。

### 使用项目保存的目标剧本类型

后台在输入加载 Session 内读取所属 Project.target_format，并传给 A 执行入口，
不再固定为 short_drama。遵循现有自由文本契约，未新增格式枚举或 v0.2 profile。
空字符串、纯空白类型或项目不存在时，在 Provider 构造前安全失败，不默认为短剧。
本轮未增加项目编辑接口或目标类型的并发版本治理。

## 验证结果

- 全量 Python：564 passed、16 skipped；修复前为 554 passed、16 skipped、1 failed。
- 新增 9 项回归：候选/状态损坏 5 项，目标类型传递 2 项，空类型阻挡 2 项。
- C 执行链及错误安全测试，加原两个串扰复现用例：31 passed。
- Ruff、compileall、pip check、git diff 检查通过。
- 测试使用临时数据库和 fake Provider；没有以真实模型质量评价代替确定性校验。

复现与回归命令，在仓库根目录及项目 Python 环境中执行：

```bash
python -m pytest -o addopts='' -q
python -m pytest tests/integration/test_single_scene_claim_and_error_safety.py tests/integration/test_single_scene_runtime_chain.py -q
python -m pytest tests/test_runtime_api.py::test_resume_returns_202_when_adapt_pending tests/test_runtime_openapi_contract.py::test_resume_keeps_202_status -q
python -m ruff check .
python -m compileall -q apps packages scripts tests
python -m pip check
```

前端代码、依赖锁文件、OpenAPI、Domain、Prompt 及数据库表结构本轮未变；
本地验证集中于受影响的 Python 路径，远端完整 CI 状态仍须在 PR 页面确认。

## C 接收及 D 验收安排

C 拉取原 PR #40 分支 `codex/c-single-scene-runtime-20261008` 的最新提交，
如有本地未提交修改先保存，勿使用强制重置。不要再次移植旧 A 编排或覆盖现有修复。
核对 PR 最新提交的 Python/Web CI，并阅读新增回归测试和发布入口校验逻辑。
本说明记录本轮三个问题已修复，不代替正式合并门禁；本轮不自动合并 main。

C 向 D 提供后端启动步骤、测试专用 Provider 注入方式、单场景复核种子和结果读取样例。
D 验证复核阻挡、运行中反馈、失败无新结果、成功后三类结果可读及刷新恢复。
fake Provider 只用于测试配置，不新增生产 API 开关；浏览器验收应连接真实测试后端。

原子发布故障注入、多个项目/运行报告绑定和真实后端浏览器验收仍按既定验收矩阵检查；
本轮没有把全部集成验收标记为完成。C 保持运行时与存储模块的后续所有权。
