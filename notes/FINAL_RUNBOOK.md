# 期末版本启动与验收指南

适用：A 本人展示；当前代码基线 main `8e74d6c`。优先复用已经验证的环境。本指南不安排答辩人员或 PPT。

## 1. 分清三条路径

| 路径 | 用途 | 模型与数据 |
| --- | --- | --- |
| 《孔乙己》只读实验工作区 | 查看真实模型保存候选、导入改编复核、导出两种稿件 | 无模型调用；需要本地真实证据 |
| 已保存台词评分工作区 | 查看模型评分、理由及工程复核异议 | 显式保存评分读回，零调用；不是历史执行重放，见第5节 |
| 旧 Windows 三轮 Demo | 成功、复核阻挡、失败保护的稳定备用演示 | fake Provider 固定样例；必须如实标注，不替代真实模型证据 |

不要同时启动占用 8001 的两套实验后端。旧 `scripts/demo/start-backend.cmd` 与 `start-web.cmd` 是中期固定样例脚本，不是本次真实文学稿的一键启动器。

## 2. 必备材料

源码、Python 环境与前端依赖之外，《孔乙己》需要仓库内相对路径：

```text
data/real_acceptance/literary-kong-yiji-cast-review-20261126/
  chapters.sqlite                 真实分析与生成检查点
  performance-state-v1.json        网页仅抽取其中 performance_review
  reading-state-v2.json            历史阅读复核与核对材料
  budget.sqlite                   保留的账本；只读展示不需要续用
  word-performance-v1/             三份已签收 Word 与原始 receipt
  word-reading-v2/                 原阅读稿及角色本
```

仅 Git clone 不包含这些私有材料。迁移时关闭相关服务后复制，保留相对路径与文件摘要；不带 `.env`、访问令牌、API Key，不自动上传到 GitHub。三份已签收 Word 摘要见 `notes/reviews/A_LITERARY_USER_ACCEPTANCE_2026-11-26.json`。

如需要全新环境：仓库根目录建立并激活虚拟环境，执行 `python -m pip install -e '.[dev]'`；在 `apps/web` 执行 `npm ci`。建议沿用 CI 的 Node 24。已有可用环境不要为演示随意升级依赖。本轮未重新验证 Windows 安装过程。

## 3. 启动《孔乙己》只读后端

在仓库根目录、已激活 Python 环境的终端 A 设置一个临时的至少 32 位 ASCII 令牌。仅填入本机网页，不发到聊天或仓库。

Linux/bash：

```bash
read -rsp '临时访问令牌（至少32位ASCII）: ' CHAPTER_EXPERIMENT_TOKEN
export CHAPTER_EXPERIMENT_TOKEN
python -m scripts.serve_chapter_readback --execute --workdir data/real_acceptance/literary-kong-yiji-cast-review-20261126
```

Windows PowerShell 可将第一步换为：

```powershell
$env:CHAPTER_EXPERIMENT_TOKEN = Read-Host '临时访问令牌（至少32位ASCII）'
python -m scripts.serve_chapter_readback --execute --workdir data/real_acceptance/literary-kong-yiji-cast-review-20261126
```

服务只监听 `127.0.0.1:8001`，不配置 Provider，拒绝写操作。端口占用时先确认原进程，不强行关闭其他服务。

终端 B 进入 `apps/web`：

```bash
VITE_CHAPTER_EXPERIMENT=true npm run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

PowerShell：

```powershell
$env:VITE_CHAPTER_EXPERIMENT = 'true'
npm.cmd run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

本机浏览器打开 `http://127.0.0.1:15174/chapter-experiment`。若服务运行在 SSH 服务器，电脑上另开终端：

```text
ssh -N -L 15174:127.0.0.1:15174 202400390026@10.102.36.220
```

此地址来自既有环境，不保证异地可达；不要为访问方便把后端改成公网监听。浏览器访问电脑的同一 URL，API 通过前端代理，无需单独暴露 8001。

## 4. 页面操作

填写：

- 项目 ID：`literary-kong-yiji`
- 运行 ID：`run:literary-kong-yiji:v016:20261126`
- 原文 SHA256：`1983cd3968e9b7bd2fe6ac73bcbfc574d4b316dc1d9c3f0bd523bd492bea40c5`
- 访问令牌：终端 A 所设临时值。

1. 点击“读取操作状态”，确认已有候选。不要点击保存原文、分析、生成等写操作。
2. 默认阅读稿可查看与下载。直接切换表演稿，应提示复核缺失且禁用 Word。
3. 导入 `performance-state-v1.json`；页面只采用其中复核记录，不替换后端候选。
4. 确认表演稿正文使用“小伙计”、原对白不变、心理信息处理说明保留。依次下载完整稿和两份角色稿。
5. 下载完整候选 JSON，确认它仍是原候选，不混入本地改写。
6. 清除复核或刷新并重新读取：表演稿应重新锁定，再次导入才可用。

后端没有离线 `reading_review` 附件，因此在线稿与旧离线材料的附录可能不同；已验证三份表演稿正文一致，不要求整份 Word 二进制相同。网页中的“待验收”是通用导出声明，不会因本地文件自述自动变成人工签收；具体已签收文件以独立记录为准。

## 5. 评分与备用路径

默认历史严格重放仍会因旧实现指纹不符报 `FROZEN_IMPLEMENTATION_CHANGED`，该结果保留。当前使用新增的显式 `--saved-readback`：核对固定公开索引和私有文件摘要、当前候选/原文/版本/提示词/评分标准绑定，从已保存原始响应重建评分，并核对工程异议。不是重跑历史实验，也不产生新评分。

停止上述后端后，持有评分私有材料时先执行 `python -m scripts.serve_fresh_quality --saved-readback`。预检通过再按 README 设置独立的 `CHAPTER_ACCESS_TOKEN`，执行 `python -m scripts.serve_fresh_quality --saved-readback --execute --port 8001`；使用的是 `fresh-archive`，不要沿用《孔乙己》的运行 ID、摘要或复核文件。缺少私有材料或绑定变化时停止，不删除校验。

旧 Windows Demo 按 `notes/handoffs/MIDTERM_DEMO_WINDOWS_2026-10-21.md` 启动；标注固定样例和 fake Provider。它用来演示控制流程，真实模型能力由另行保存的运行与结果说明。

## 6. 失败与退出

- 缺材料：停止，不付费重跑补材料；只展示已有签收 Word，并说明网页条件缺失。
- 401：核对临时令牌。403：只读保护符合预期，不解除它。
- 复核不匹配：检查运行、版本和文件；不要手改摘要或删除校验。
- Word 显示异常：检查目标机字体与分页，保留原文件；不要把浏览器预览当 Word 验收。
- 退出时两个服务终端 Ctrl+C，关闭 SSH 隧道；清除终端令牌环境变量（bash `unset CHAPTER_EXPERIMENT_TOKEN`，PowerShell `Remove-Item Env:CHAPTER_EXPERIMENT_TOKEN`）。

自动复验可在 `apps/web` 设置 `PYTHON` 为项目解释器后执行 `node scripts/check-performance-export.mjs --backend`。它会自行启动服务，要求 8001 空闲；不应与手工后端并行。成功是保存候选只读联调通过，不是再次调用真实模型。

## 7. 私有材料备份范围与恢复核验

源码应另行保留对应提交号；未提交的本轮变更不能只用 main 的 SHA 表示。以下是两条只读展示路径的材料清单，不是全部实验历史的归档清单，也不是公开发布包：

| 仓库内相对路径 | 保存内容 |
| --- | --- |
| `data/real_acceptance/literary-kong-yiji-cast-review-20261126/` | 第2节列出的检查点、复核 JSON、账本与 Word 目录；保留各 Word 目录的 receipt |
| `data/real_acceptance/fresh-workflow-20261125-relay-fix/chapters.sqlite` | 评分对应的原候选检查点 |
| `data/real_acceptance/fresh-quality-20261125/` | 全部六个冻结文件：manifest、result、raw-1/2/3 JSON、budget.sqlite；勿向此目录添加额外文件 |
| `data/real_acceptance/fresh-quality-review-20261125/review.json` | 三条绑定的工程异议 |
| `notes/reviews/`（随源码保存） | 用户签收摘要、评分公开索引及验收说明 |

备份顺序：

1. 停止相关后端与写入任务，再复制，避免复制到 SQLite 写入中的不一致状态。若看到 `-wal`/`-shm` 文件，先确认连接确实关闭，不要直接删除它们。
2. 仅复制上述明确材料到个人受控备份位置，保持目录结构；不要打包整个工作区、`.env`、SSH 密钥、令牌或浏览器登录信息。材料包含原文及模型响应，不能当作公开脱敏数据。
3. 对源文件和副本逐文件计算 SHA256，并比较文件清单与摘要。校验清单存放在备份目录外层，不写入冻结的评分目录。摘要相同只证明复制一致，不等于已扫描全部内容并确认无凭证。
4. 在独立恢复目录放入匹配源码与私有材料，先运行评分 `--saved-readback` 预检，再按第3—5节做完整页面读回和下载。文学后端不加 `--execute` 只输出 dry-run，**不校验数据库内容**，不能当作恢复验收。
5. 记录源码 SHA、材料摘要、验收日期、操作系统、浏览器及 Word 版本。恢复成功后保留原始副本，不覆盖已签收文件。

本清单尚不代表已经完成异盘备份、凭证审查或最终电脑恢复演练；这些事项仍在冻结清单中待完成。
