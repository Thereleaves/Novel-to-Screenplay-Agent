# E2E 测试 (Playwright)

> **状态：MINIMUM VIABLE / PLANNED**
>
> 当前仅保留最小 smoke 测试，确保页面可正常渲染和导航。
> 完整 E2E 覆盖待 API contract 稳定、页面组件 data-testid 规范化后补充。

## 环境准备

```bash
# 安装依赖
npm install

# 安装浏览器
npx playwright install chromium
```

## 运行测试

```bash
# 运行 smoke 测试
npm run e2e

# 指定用例
npm run e2e -- smoke

# 生成 HTML 报告
npm run e2e -- --reporter=html
npx playwright show-report

# 调试模式
npm run e2e -- --headed
npm run e2e -- --debug
```

## 当前测试用例

| 文件 | 内容 | 状态 |
|------|------|------|
| `smoke.spec.ts` | 首页加载 + 侧边栏导航 | ✅ SMOKE |

## 后续计划

待 API contract 稳定后补充：
- 各页面核心交互测试
- 导入流程测试
- 结构确认修正测试
- 导出功能端到端测试
- 运行抽屉 SSE 事件测试
