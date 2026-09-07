# 小说转剧本 Agent · 前端

> P0 阶段前端实现：React + TypeScript + Vite + Ant Design

## 功能模块

| 页面 | 路径 | 状态 |
|------|------|------|
| 项目首页 | `/` | ✅ 已完成 |
| 导入页 | `/import` | ✅ 已完成 |
| 结构确认页 | `/structure/:projectId` | ✅ 已完成 |
| 剧本页 | `/screenplay/:projectId` | ✅ 已完成 |
| 角色本页 | `/rolebook/:projectId` | ✅ 已完成 |
| 对照页 | `/compare/:projectId` | ✅ 已完成 |
| 运行抽屉 | 全局组件 | ✅ 已完成 |

## 技术栈

- **框架**: React 18 + TypeScript
- **构建**: Vite 5
- **UI 组件**: Ant Design 5（暗色主题）
- **状态管理**: Zustand
- **路由**: React Router 6
- **编辑器**: TipTap（预留接入）
- **HTTP**: Fetch + SSE 实时事件

## 目录结构

```
apps/web/
├── src/
│   ├── api/              # API 客户端（SSE/Idempotency/409处理）
│   ├── components/       # 8 个公共组件
│   ├── layouts/          # 主布局
│   ├── mock/             # Mock 数据
│   ├── pages/            # 6 个核心页面
│   ├── store/            # Zustand 全局状态
│   ├── types/            # TypeScript 类型定义
│   ├── App.tsx           # 路由配置
│   ├── main.tsx          # 入口文件
│   └── index.css         # 全局样式
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json
└── .gitignore
```

## 快速开始

```bash
# 安装依赖
cd apps/web
npm install

# 启动开发服务器
npm run dev
# → http://localhost:5173

# 构建生产版本
npm run build
```

> 无需后端也可预览：当前使用 Mock 数据，打开页面即可浏览全部交互。

## 公共组件

| 组件 | 说明 |
|------|------|
| `RunDrawer` | 运行抽屉（8阶段进度/Token/问题列表/重试） |
| `StageProgress` | 8 阶段进度条 |
| `ConfidenceBadge` | 置信度标签（高/中/低） |
| `EvidenceLevelTag` | 证据等级标签（E1-E5） |
| `TransformationBadge` | 变换类型标签（5种） |
| `SourceSpanLink` | 原文引用链接 |
| `VersionMeta` | 版本元信息 |
| `ImpactPreview` | 修正影响预估弹窗 |

## 配色规范

- 置信度：绿 ≥0.85 / 黄 0.70-0.85 / 红 <0.70
- 变换类型：QUOTE 绿 / PARAPHRASE 黄 / VISUALIZE 蓝 / COMPRESS 紫 / ADDITION 红
- 证据等级：E1 深绿 → E5 浅红

## 后续计划

- [ ] 接入真实后端 API
- [ ] TipTap 富文本编辑器集成
- [ ] Vitest 单元测试
- [ ] Playwright E2E 测试
- [ ] P1 功能：高级编辑、多人协作、模板库
