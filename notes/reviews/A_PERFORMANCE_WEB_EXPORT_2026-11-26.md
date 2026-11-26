# 网页表演稿导出接入验收

基线：PR #59 / main `8abe711`。工作分支：`codex/a-performance-web-export-20261126`。

## 实现范围

- 实验候选阅读组件新增阅读稿／表演稿选择；预览与 Word 使用相同模式、角色范围。
- 支持本地导入独立 `performance_review` 对象，或含此字段的状态文件，最大 2 MB。只抽取改编记录，不替换当前候选、原文、运行或角色数据。
- 调用既有来源绑定验证；未匹配时阻挡表演 Word，仍可阅读原稿或下载原候选 JSON。
- 导入不认证文件作者或改编质量，不自动标成人工签收；刷新、切换状态或清除后失效，无服务端写入、模型调用或费用。
- JSON 下载保持原候选，不包含本地导入改编；Word 文件名明确区分稿件模式。
- 现有实验开关 `VITE_CHAPTER_EXPERIMENT=true` 必须启用；普通剧本页不变。

## 验证

- 组件及导出工具关联测试：76 通过。
- 全量 Web：558 通过、1 跳过，67.50 秒。
- 默认生产构建、启用实验开关的生产构建、ESLint、git diff --check 通过。
- 覆盖缺失/错误运行/过期版本/未知角色/超大文件/null、选择角色、原 JSON 不污染、原 state 不变、异步导入跨状态失效。
- 既有 jsdom getComputedStyle 提示、依赖 buffer 外置及产物体积提示仍存在，未导致测试或构建失败。

## Chromium 浏览器补验

执行：在 `apps/web` 目录运行 `node scripts/check-performance-export.mjs`。脚本需要服务器本地保留的《孔乙己》验收数据；这些数据未纳入 Git，缺少数据时不能将此项当作通用 CI 测试。

真实 Chromium 加载实际 ChapterCandidateView 组件，使用隔离 Vite 测试页与固定只读来源；没有接入后端 API，也没有伪装成生产端到端验收。

- 缺少复核时表演 Word 禁用；错误 revision/source/quote 文件均拒绝。
- 导入完整状态文件时，只采用 performance_review；不采用其伪造 generation_result。
- 完整表演稿、孔乙己角色稿、小伙计角色稿均成功下载，DOCX 段落文字与此前用户验收的三份 Word 逐段一致。
- 阅读稿 DOCX 与阅读 v2 逐段一致；JSON 与原候选导出精确一致。
- 清除及刷新均使本地复核失效，表演 Word 重新禁用。
- 桌面 1280 与手机 390 宽度截图已生成；手机截图已检查，文字与控制项可见。该隔离页不包含应用外壳样式，不作为完整应用视觉验收。
- 页面异常 0，非本地或非 GET 请求 0，模型调用 0，服务端写入 0。
- 原 reading-state、performance-state、budget.sqlite、chapters.sqlite 摘要保持不变。

本地证据目录：`data/real_acceptance/performance-web-1795672414939`，含 receipt.json、四份 Word、原候选 JSON、两张截图。首次测试启动因测试入口 JSX 未转换失败，改为 React.createElement 后完整复跑通过；未修改业务规则规避检查。

仍未宣称后端联调或 Windows Word 视觉验收。上一版用户签收仅适用于原三份样例文件。本轮不修改这些文件，也未提交推送。
