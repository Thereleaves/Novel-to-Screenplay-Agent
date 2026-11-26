# 表演稿真实只读后端联调

基线：PR #60 / main `cf30050`。本轮不改业务代码，只扩展浏览器验收工具的 `--backend` 模式。

## 路径与边界

真实 Chromium → 正式 `/chapter-experiment` 页面 → Vite 代理 → `scripts.serve_chapter_readback` → `create_chapter_experiment_app` → 原有 `chapters.sqlite`（read_only=True）。服务不配置 Provider，不加载模型密钥，不执行分析、生成或发布。临时访问令牌只驻留进程内存，不写入证据。

执行命令（在 apps/web，PYTHON 使用项目虚拟环境解释器）：

```sh
PYTHON=/path/to/project/.venv/bin/python node scripts/check-performance-export.mjs --backend
```

需要本地 `data/real_acceptance/literary-kong-yiji-cast-review-20261126` 原证据；缺少材料不可偷偷重新付费生成。8001 已被占用时直接停止，不连接或关闭既有服务。测试完成自动退出自己启动的服务。

## 通过项

- 真实 API 读取结果与已保存候选一致，版本一致；网页经过正常鉴权与状态读取入口。
- 无令牌读取 401；携带令牌 POST commands 被只读中间件拒绝为 403。
- 缺失复核禁用表演 Word；错误版本、来源摘要及引用均被拒绝。
- 三份表演 Word 下载成功，正文逐段与此前用户签收样例一致；原始 SOURCE_ORDER_PARTIAL 警告仍保留。
- JSON 与真实 API 状态的原候选导出精确一致，不混入本地改编。
- 阅读 Word 与当前 API 状态的共享阅读导出逐段一致。
- 清除本地复核及刷新重新连接后，表演 Word 重新禁用。
- 页面异常 0，浏览器非本地或非 GET 请求 0；安全探测的 POST 由脚本单独发出并收到 403。
- 模型调用 0，数据库写入 0，原状态文件、检查点与预算账本摘要不变。

原后端不返回离线 reading_review，因此没有为了逐字对齐旧附件而注入或伪造它。三份表演稿只声明正文与签收样例相同，不宣称整个文件或附录相同；阅读稿也按当前真实状态核对。

本地证据：`data/real_acceptance/performance-web-1795678547999`，含 receipt.json、下载文件、桌面及手机截图。首次联调因页面同时存在两个 status 元素造成测试定位歧义，限定到“候选阅读与导出”区域后完整复跑通过，无业务代码修改。

此结果覆盖保存候选的真实只读联调，不代表新模型生成、任意输入质量或 Windows Word 排版验收。未提交推送。
