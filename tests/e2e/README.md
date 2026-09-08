# E2E 测试 (Playwright)

## 环境准备

```bash
# 安装 Playwright
npm install -D @playwright/test

# 安装浏览器
npx playwright install chromium
```

## 运行测试

```bash
# 运行全部 E2E 测试（会自动启动前端开发服务器）
npx playwright test

# 运行指定用例
npx playwright test T01
npx playwright test T05
npx playwright test T11

# 生成 HTML 报告
npx playwright test --reporter=html
npx playwright show-report

# 调试模式（带浏览器界面）
npx playwright test --headed
npx playwright test --debug
```

## 测试用例清单

| 编号 | 文件 | 内容 |
|------|------|------|
| T01 | `T01-project-list.spec.ts` | 项目列表展示 |
| T02 | `T01-project-list.spec.ts` | 创建新项目 |
| T03 | `T03-import.spec.ts` | 导入页填充演示文本 |
| T04 | `T03-import.spec.ts` | 导入页手动粘贴文本 |
| T05 | `T05-structure.spec.ts` | 结构确认页场景树 |
| T06 | `T05-structure.spec.ts` | 结构确认页 Tab 切换 |
| T07 | `T05-structure.spec.ts` | 低置信度队列排序 |
| T08 | `T08-screenplay.spec.ts` | 剧本页场次和剧本块 |
| T09 | `T09-rolebook.spec.ts` | 角色本角色切换 |
| T10 | `T10-compare.spec.ts` | 对照页双栏高亮 |
| T11 | `T11-export.spec.ts` | 导出面板格式切换和预览 |
| T12 | `T12-run-drawer.spec.ts` | 运行抽屉阶段进度和问题 |
