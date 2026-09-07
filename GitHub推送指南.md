# 前端代码推送到 GitHub 操作指南

## 项目信息

- **仓库地址**: https://github.com/Thereleaves/Novel-to-Screenplay-Agent
- **PR 地址**: https://github.com/Thereleaves/Novel-to-Screenplay-Agent/pull/1
- **前端目录**: `apps/web/`
- **技术栈**: React 18 + TypeScript + Vite + Ant Design + Zustand

---

## 方法一：如果 PR #1 是前端开发分支（推荐）

如果 PR #1 对应的分支已经存在，并且你想把代码追加到那个分支上：

### 1. 克隆仓库并切换到 PR 分支

```bash
# 克隆仓库
git clone https://github.com/Thereleaves/Novel-to-Screenplay-Agent.git
cd Novel-to-Screenplay-Agent

# 查看所有分支，找到 PR 对应的分支名
git branch -a

# 切换到 PR 对应的分支（假设分支名是 frontend 或 feat/frontend）
git checkout <分支名>
```

### 2. 复制前端代码到仓库

将以下整个目录复制到仓库中：

```
源目录（当前项目）：
  apps/web/

目标目录（GitHub 仓库）：
  apps/web/    ← 直接覆盖/粘贴整个 web 文件夹
```

> 注意：如果仓库中已经有 `apps/web/` 目录，请先备份再覆盖。

### 3. 提交并推送

```bash
# 查看变更
git status

# 添加所有变更
git add apps/web/

# 提交（请根据实际情况修改描述）
git commit -m "feat(frontend): 完成 P0 前端框架及6个核心页面

- 项目首页：项目列表、创建、删除
- 导入页：文件上传/粘贴、字符统计、开始解析
- 结构确认页：场景树、角色表、台词表、低置信度队列
- 剧本页：场次目录、剧本编辑器、证据面板
- 角色本页：角色切换、场景摘要、台词表
- 对照页：双栏双向高亮、变换类型编码、问题列表
- 运行抽屉：8阶段进度、Token用量、问题列表、重试
- 8个公共组件：RunDrawer、ConfidenceBadge、EvidenceLevelTag 等
- 完整 Mock 数据，可离线预览全部交互"

# 推送到远程分支
git push
```

---

## 方法二：从本地项目直接推送到新分支

如果你想从当前项目目录直接推送：

### 1. 初始化 git 并关联远程仓库

在项目根目录（即包含 `apps/` 的目录）执行：

```bash
cd "你的项目目录路径"

# 初始化 git（如果还没有）
git init

# 添加远程仓库
git remote add origin https://github.com/Thereleaves/Novel-to-Screenplay-Agent.git

# 拉取远程最新代码（避免冲突）
git fetch origin

# 创建新分支（比如 feat/frontend-framework）
git checkout -b feat/frontend-framework
```

### 2. 创建根目录 .gitignore（如果还没有）

```bash
# 根目录 .gitignore
echo "node_modules/" >> .gitignore
echo "dist/" >> .gitignore
echo "*.log" >> .gitignore
echo ".DS_Store" >> .gitignore
echo ".env" >> .gitignore
echo "*.local" >> .gitignore
```

### 3. 提交并推送

```bash
git add .
git commit -m "feat(frontend): 初始化前端项目框架 - 6个页面 + 运行抽屉 + Mock数据"
git push -u origin feat/frontend-framework
```

### 4. 创建 PR

推送成功后：
1. 打开 https://github.com/Thereleaves/Novel-to-Screenplay-Agent
2. 会自动出现 "Compare & pull request" 提示，点击
3. 填写 PR 标题和描述
4. 选择 base 分支（通常是 main 或 develop）
5. 点击 "Create pull request"

---

## 方法三：如果你已经 fork 了仓库

```bash
# 克隆你的 fork
git clone https://github.com/你的用户名/Novel-to-Screenplay-Agent.git
cd Novel-to-Screenplay-Agent

# 添加上游仓库
git remote add upstream https://github.com/Thereleaves/Novel-to-Screenplay-Agent.git

# 创建分支
git checkout -b feat/frontend

# 复制 apps/web/ 目录到仓库中
# （手动复制整个 web 文件夹到 apps/ 下）

# 提交推送
git add apps/web/
git commit -m "feat(frontend): 添加前端框架及6个核心页面"
git push -u origin feat/frontend
```

然后在 GitHub 上从你的 fork 向主仓库发起 PR。

---

## 前端代码文件清单

```
apps/web/
├── .gitignore              # Git 忽略文件
├── package.json            # 依赖配置
├── vite.config.ts          # Vite 配置 + API 代理
├── tsconfig.json           # TypeScript 配置
├── tsconfig.node.json
├── index.html              # HTML 入口
├── preview.html            # 纯 HTML 预览版（无需 npm）
└── src/
    ├── main.tsx            # React 入口，Ant Design 暗色主题
    ├── App.tsx             # 路由配置（6 个页面）
    ├── index.css           # 全局样式
    ├── vite-env.d.ts
    ├── types/index.ts      # 全部领域类型（16 接口 + 12 枚举）
    ├── mock/data.ts        # 完整 Mock 数据
    ├── api/client.ts       # API 客户端（SSE/Idempotency/409处理）
    ├── store/useStore.ts   # Zustand 全局状态
    ├── layouts/MainLayout.tsx  # 主布局（侧边栏+Header+抽屉）
    ├── components/         # 8 个公共组件
    │   ├── RunDrawer.tsx
    │   ├── StageProgress.tsx
    │   ├── ConfidenceBadge.tsx
    │   ├── EvidenceLevelTag.tsx
    │   ├── TransformationBadge.tsx
    │   ├── SourceSpanLink.tsx
    │   ├── VersionMeta.tsx
    │   └── ImpactPreview.tsx
    └── pages/              # 6 个核心页面
        ├── ProjectList.tsx
        ├── ImportPage.tsx
        ├── StructureConfirm.tsx
        ├── ScreenplayPage.tsx
        ├── RolebookPage.tsx
        └── ComparePage.tsx
```

---

## 本地运行验证

推送前建议先在本地运行验证：

```bash
cd apps/web
npm install
npm run dev
# 打开 http://localhost:5173
```

如果没有网络，可直接打开 `preview.html` 查看 UI 效果。

---

## PR 描述建议模板

```markdown
## 变更说明

完成 P0 阶段前端框架搭建及 6 个核心页面实现。

## 主要内容

- ✅ 项目首页：项目列表、创建、删除
- ✅ 导入页：文件上传/粘贴文本、字符统计、开始解析
- ✅ 结构确认页：场景树、角色表、台词表、低置信度待确认队列
- ✅ 剧本页：场次目录、剧本块编辑区、证据面板、版本元数据
- ✅ 角色本页：角色切换、场景摘要、台词表（接话提示/情绪）
- ✅ 对照页：双栏双向高亮、5种变换类型颜色编码、校验问题列表
- ✅ 运行抽屉：8阶段进度、Token用量、问题列表、失败重试
- ✅ 8 个公共组件 + 完整 Mock 数据
- ✅ API 客户端框架（SSE 实时事件、Idempotency-Key、409 冲突处理）

## 技术栈

- React 18 + TypeScript
- Vite 构建工具
- Ant Design 5（暗色主题）
- Zustand 状态管理
- TipTap（预留，剧本编辑器可后续接入）

## 后续待办

- [ ] 接入真实后端 API（当前使用 Mock）
- [ ] TipTap 富文本编辑器集成
- [ ] Vitest 单元测试
- [ ] Playwright E2E 测试
```
