# B → A Handoff：`QUOTE` 保真校验（跨 owner 修改）

> 日期：2026-09-27 · 触发人：骑士（B）指示 · 实施方：B · **待 A 接受、调整或驳回**
>
> 涉及 A-owned 文件：`packages/agent/screenplay_normalization.py`、`tests/agent/test_screenplay_normalization.py`

## 1. 为什么由 B 动 A 的文件

B1 交付（`notes/eval/vs1b_scene_acceptance_v0.1.md` §8）在核对仓库时发现：`transformation_type` 是**模型自报、全仓库无任何判定**的标签——`QUOTE` 与 `PARAPHRASE` 的区别只存在于模型意图里。因此「把改写内容标成 `QUOTE`」可以穿过当时全部确定性检查（`vs1b-sem-009` 即为该样例）。

按团队约定，`packages/agent/` 属 A 的范围，B 只提意见。本次在骑士明确指示下由 B 实施，故以本 handoff 记录全部改动、口径决策与风险，**最终取舍权在 A**。

## 2. 改动清单

### A-owned 文件

| 文件 | 改动 |
|---|---|
| `packages/agent/screenplay_normalization.py` | 新增 `_quote_fingerprint()`；在 raw 块循环中新增 `QUOTE` 保真守卫（4 行） |
| `tests/agent/test_screenplay_normalization.py` | 参数化失败用例新增 `quote_not_verbatim`；新增 3 条聚焦测试 |

### B-owned 文件（受影响的对齐）

| 文件 | 改动 |
|---|---|
| `tests/fixtures/vs1b_semantic/vs1b-sem-009.json` | `error_class` 由 `semantic` 改为 `deterministic`，预期错误码 `VS1B_NORMALIZATION_FAILED` |
| `tests/fixtures/vs1b_semantic/vs1b-sem-004.json` | 被降级为旁白的那一块由 `QUOTE` 改标 `PARAPHRASE`（见 §5 回归说明） |
| `notes/eval/vs1b_scene_acceptance_v0.1.md` | §2.1 补入该检查；§2.2 `fidelity` 行改写；§4 样例表、§7 计数、§8 全节更新 |

## 3. 口径决策（三项，均可由 A 调整）

| 决策项 | 取值 | 理由 |
|---|---|---|
| 比对范围 | **任何引用 `line_id` 的块**，不限于 `DIALOGUE` | `QUOTE` 的语义承诺是逐字引用，与块类型无关；承载旁白的 `ACTION` 块同样需要约束。仅对 `DIALOGUE` 会留下同类缺口 |
| 容差 | 比对前**去除全部空白**（含全角空格）；**标点差异视为偏差** | 只忽略不可见空白，保证模型不会因排版差异白白消耗一次 repair；标点属内容层，缺失句末标点确为实质偏差 |
| 失败后果 | 抛 `ValueError` → `VS1B_NORMALIZATION_FAILED`（消耗一次 repair） | 与既有 raw-to-canonical 失败路径一致，不新增错误码、不改 Domain |

守卫实现：`_quote_fingerprint(text) == "".join(text.split())`，两处比较（块正文 vs 所引台词文本）。

## 4. 未改动项（有意为之）

- **prompt 未改**：`screenplay_generate@v0.1` 的 `SYSTEM_MESSAGE` 规则 6「关键原句用 QUOTE，改写用 PARAPHRASE」是既有指令，本次未加强措辞。若实测误伤率高，加强措辞属 prompt 变更，走「提出变更 → impact audit → 新版本」流程，不在本 PR 静默改；
- **Domain 未改**：复用既有 `TransformationType` 枚举与 `VS1B_NORMALIZATION_FAILED`；
- **未新增错误码或字段**。

## 5. 风险与回归

**已知风险（误伤）**：模型意图 `QUOTE` 但输出差一个标点或个别字，会被判失败并消耗一次 repair。缓解：容差已忽略全部空白；repair 路径会把校验失败信息回喂模型（C 的 `generate_json()`）。若真实运行显示误伤率偏高，可选项为（a）放宽容差（如仅比较去除空白与标点后的骨架）、（b）加强 prompt 措辞——两者都请 A 定。

**回归说明**：B 的 `vs1b-sem-004`（改派后台词被降级成旁白）原本把该块标为 `QUOTE`，新守卫会在「类型检查」之前先触发，使其首错变为正文不一致。为保持该样例原本验证的失败路径（`Character line must be DIALOGUE`），该块改标 `PARAPHRASE`。语义与预期错误码不变。

## 6. A 的选项

1. **接受**：该守卫进入 main，B 侧 `vs1b-sem-009` 保持 `deterministic` 分类；
2. **调整容差/范围**：A 直接在其分支上修改，B 依结果同步 B 侧样例与验收说明；
3. **驳回**：B 回退本 handoff 涉及的全部改动，`vs1b-sem-009` 退回 `semantic` 分类，缺口重新登记（原始事实记录在 `vs1b_scene_acceptance_v0.1.md` §8.1，不会丢失）。

## 7. 本地验证

- `pytest`：全量 **430 passed, 16 skipped**（A 侧 +4：3 条新测试 + 1 条参数化用例；B 侧样例改判后 1 条语义用例转为确定性用例）
- `ruff check .` 与 `compileall`：通过
- Provider 调用：**0**（纯离线；本改动不触碰任何 Provider 路径）
