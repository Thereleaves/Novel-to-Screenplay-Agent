# 小说转剧本 Agent · 前端开发

工作台使用 React 18、TypeScript、Vite、React Router、Ant Design 和 Zustand。要体验完整的导入、生成、逐句评改与 Word 导出流程，请先按[仓库首页](../../README.md)安装前后端依赖。

## 选择启动方式

- **完整工作台。** 在仓库根目录执行 `npm --prefix apps/web run build` 和 `python -m scripts.serve_main_demo --init-budget`，打开 <http://127.0.0.1:8002/projects>。FastAPI 在同一地址提供网页、全文接口和存档。修改前端后需重新构建。
- **只调试界面。** 在 `apps/web/` 下执行 `npm ci` 和 `npm run dev`，打开 <http://localhost:5173/archive> 即可查看只读样例。Vite 默认将 `/api` 代理到 `localhost:8000`，项目读写依赖后端。全文工作台的本地服务有同源检查，验证完整流程请使用上面的同址启动方式。
- **浏览器回归。** 下面的 Playwright 命令自行启动测试服务。运行前先关闭占用对应端口的本地开发服务。无需将 `USE_MOCK_API` 改为 `true`，也无需模型密钥。

## 全文工作区

[路由](src/App.tsx)中的 `/projects/:projectId/fulltext/:stage` 由 [FullTextPage](src/pages/FullTextPage.tsx) 统一读取项目绑定。进入 `scoring` 时直接读取快速初稿，原先选择的严格模式偏好仍保存在当前浏览器会话中。

| 页面 | 主要入口和行为 |
| --- | --- |
| `/projects` | [ProjectList](src/pages/ProjectList.tsx) 根据 `draftSummary` 展示台词总数、已评句数和旧版报告状态。有对白的完整快速初稿可从卡片直达评分。 |
| `fulltext/import` | 保存原文和分段上限，已经绑定原文的项目不能被另一次导入覆盖。 |
| `fulltext/review` | 快速模式使用 [FullTextDraft](src/components/FullTextDraft.tsx) 生成并集中调整，严格模式使用 [ChapterWorkbench](src/components/ChapterWorkbench.tsx) 逐单元确认。 |
| `fulltext/scoring` | [DraftPolish](src/components/DraftPolish.tsx) 展示逐句报告、待评范围、低分原因、改写建议及采用记录。 |
| `fulltext/screenplay`、`fulltext/rolebook`、`fulltext/compare` | 读取当前版本，按范围查看剧本、角色本或原文对照。快速稿在浏览器内生成原生 DOCX，也可单独导出完整 JSON。 |
| `/archive` | [ClassroomArchive](src/pages/ClassroomArchive.tsx) 加载 `public/archive.json` 和 `public/scenes.json`。此页面不依赖个人项目数据库。 |

### 快速初稿的读写约定

下表以 `/api/projects/{projectId}` 为前缀。项目卡片通过项目列表获取摘要，无需逐个加载全文。

| 请求 | 作用 |
| --- | --- |
| `GET /fulltext`、`PUT /fulltext` | 读取项目绑定，或首次保存原文并建立分段。 |
| `GET /draft` | 读取初稿、生成阶段、已完成单元、当前版本和评改状态。刷新和轮询只读取。 |
| `POST /draft/start` | 经用户确认后启动或接续生成。按完整单元保存。 |
| `PATCH /draft` | 修正内容、类型或说话人。手动修改会使对应场次的评分失效。 |
| `POST /draft/optimize` | 确认额度后评一场或全部待评场次。每批最多 24 句，逐句校验，缺失结果单独补评。 |
| `POST /draft/decision` | 绑定版本、来源及报告，按句采用、保留或恢复。发生版本冲突时先重新读取当前稿。 |

### 接口类型

[导出脚本](scripts/export_openapi.py)从基础 FastAPI 应用生成 `openapi.json`，再生成 `src/api/generated-schema.d.ts`。例如项目卡片所需的 `draft_summary` 经 [adapter](src/adapters/index.ts) 转为页面使用的 `draftSummary`。全文演示接口由[启动脚本](../../scripts/serve_main_demo.py)额外挂载，具体字段还需对照[全文桥接代码](../../apps/api/fulltext_bridge.py)、[初稿接口](../../apps/api/fulltext_draft.py)和[评分接口](../../apps/api/draft_polish.py)。

在仓库根目录激活 Python 环境后进入 `apps/web`。使用 Bash 执行下列命令更新并检查生成文件。修改契约时应审阅两个文件的差异并一同提交。

```bash
cd apps/web
PYTHON="$(command -v python)" npm run openapi:generate
git diff -- openapi.json src/api/generated-schema.d.ts
```

## 验证

在 `apps/web` 目录下运行。章节测试需要当前终端可以找到已安装项目依赖的 Python，必要时通过 `PYTHON` 指定解释器路径。

```bash
npm run lint
npm test
npm run test:dependency-compat
npm run build
npx playwright install chromium
npm run e2e
npm run e2e:chapter
npm run e2e:decision
```

- `npm run e2e` 在 5173 端口检查基础页面、跳转、复核和下载。部分场景由浏览器拦截请求提供固定响应。
- `npm run e2e:chapter` 和 `npm run e2e:decision` 在 15174 和 8001 端口运行隔离的章节流程，使用测试模型适配器和合成确认记录。两条命令需要顺序执行。
- 只检查逐句评改界面时运行 `npm test -- src/components/__tests__/DraftPolish.test.tsx`。配套后端回归见[逐句评改测试](../../tests/test_draft_polish.py)和[初稿恢复测试](../../tests/test_fulltext_draft_resume.py)。

## 旧单场入口

历史项目仍可从 `/projects/:projectId/{import,structure,screenplay,rolebook,compare}` 进入单场流程。`?run=<run_id>` 指定要读取的运行，恢复前需检查项目归属。结构复核列表来自待处理的对白，确认后显式继续生成。HTTP 202 仅表示任务已接收，校验和产物需另读结果。

旧单场页面的 Markdown、HTML 格式的 `.doc` 和视图数据 JSON 与全文工作区的 DOCX 导出分别实现。旧版独立后端验收所需的种子与配置见[单场验收说明](../../notes/handoffs/D_PR42_FIX_RECEIPT_2026-10-16.md)。
