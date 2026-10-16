# 小说转剧本 Agent · 前端

截至 2026-10-16：D runtime 接线使用正式 FastAPI OpenAPI；PR #42 的运行定位和
验收脚本已由 A 代修。浏览器模拟回归通过不代表真实后端验收完成。

## 基线与启动

当前 D 交付分支 `codex/d-single-scene-acceptance-20261014` 基于 main@785034e，
后者已包含 PR #40/#41。部署时前后端须采用兼容基线。

技术栈：React 18、TypeScript、Vite 8、React Router 7、Ant Design 5、Zustand。
这些工具版本沿用已验证的 main/recovery 工程链；未引入新框架或 P1 编辑器。

```bash
cd apps/web
npm ci
npm run dev
```

默认使用真实 API，开发代理指向 `http://localhost:8000`。`src/api/client.ts` 的
`USE_MOCK_API` 目前显式为 false；离线演示需在本地改为 true，不把该改动提交为
生产接线结果。Mock 页面不是集成验收凭证。环境文件、密钥不可提交。

路由：`/projects`，以及 `/projects/:projectId/{import,structure,screenplay,rolebook,compare}`。
URL 中的 `?run=<run_id>` 可恢复指定运行；显式 URL 优先于内存旧 run，恢复前验证项目归属。
这不是项目运行列表 discovery；没有 run 参数/内存运行时不会自动挑选最新运行。
source ID 仍来自导入会话，刷新后原文证据恢复尚需单独接通，不与 run 恢复混为一谈。

## 类型和数据流

```text
真实 FastAPI app
  → openapi.json
  → src/api/generated-schema.d.ts
  → API client → Service/Adapter → ViewModel → 页面
```

生成命令（需要安装后端 Python 依赖）：

```bash
PYTHON=/path/to/project/.venv/bin/python npm run openapi:generate
git diff --exit-code -- openapi.json src/api/generated-schema.d.ts
```

不使用临时 `openapi-schema.json` 或手写假路由构造契约。
请求 `AcceptReviewRequest` 与五个响应模型均从真实 OpenAPI 导入；`manual-contracts.ts`
仅保留上传 unknown 响应及 legacy Mock queue 等尚未发布的本地类型。
`mock/types.ts` 与 ViewModel 不是第二套 Domain contract。

## Runtime 行为

| 能力 | 当前行为 |
|---|---|
| 结构 | GET run structure，返回 canonical Characters/Scenes/DialogueLine |
| 证据 | GET source spans，按 source_span_ids 精确关联 |
| 复核队列 | 从 canonical `review_status=PENDING` 推导，不调用 Mock-only 列表 API |
| 确认/改派 | POST canonical dialogue review ID；独立 decision_id，同会话相同请求重试复用 |
| 版本冲突 | 409 后刷新当前结构版本，不无条件重放旧请求 |
| 继续生成 | 仅 ADAPT/PENDING 且无未决 review 时允许，显式 POST resume |
| 202 | 仅表示请求被接受；不表示产物生成或校验完成 |
| 结果 | GET results；支持 lowercase ArtifactEnvelope，null/[] 为未就绪 |
| 校验 | validation=null 时仍可展示已有剧本/证据，不捏造校验通过 |
| 切换项目/运行 | 清理旧数据，丢弃切换前的异步响应与轮询回调 |

APPROVED 的低 confidence 台词不会再次进入复核队列。缺少置信度时显示未提供，
不填 1.0、不因人工审批抬高分数。UNKNOWN 的 expected_speaker_id 可为 null。
改派候选限制在当前 scene.cast_ids 内；最终合法性由服务端验证。

真实模式禁用未接后端的删除项目；合并/拆分场景、legacy inline 归属编辑和失败阶段
重试也不伪装成可保存的操作。人物/场景级其他 review 没有对应 acceptance 接口时
仍会阻挡 resume，不把空的台词队列称作全部完成。

## 导出边界

浏览器本地导出 Markdown、HTML-based Word `.doc`、ViewModel JSON。
Word 不是原生 DOCX，JSON 不是持久化的 canonical ArtifactEnvelope。
角色本列表来自 runtime results；缺失角色本时禁止预览/下载，不能回退导出剧本。
当前没有后端导出 API，不修改项目为 EXPORTED，不新增 P1 导出框架。

## 验证

```bash
npm run lint
npm test
npm run build
npm audit --audit-level=high
npx playwright install chromium
npm run e2e
```

Runtime 浏览器回归通过 Playwright route 提供合成响应；对应 JSON fixture 同时由
Python 的真实 C response models 和 A validators 验证。该测试不调用 LLM、SQLite
生产发布事务或真实调度器。本机 Node 25 的通过不能替代远端 Node 24 CI。

真实后端验收入口为 `npm run e2e:acceptance`。独立 C 环境和种子未就绪时为 BLOCKED，
不是 PASS；配置、结果材料和责任划分见
[`D_PR42_FIX_RECEIPT_2026-10-16.md`](../../notes/handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。

详见 `notes/reviews/A_D_FRONTEND_AUDIT_2026-10-01.md` 与 `notes/AI_HANDOFF.md`。
