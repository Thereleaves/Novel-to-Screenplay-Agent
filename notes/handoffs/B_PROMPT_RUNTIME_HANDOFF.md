# B Handoff：Prompt Runtime Assets（`B-P0.1 Prompt Runtime Freeze`）

> 交付方：B — AI / Prompt / 评测 · 日期：2026-09-15
> 对应任务：`B-P0.1 Prompt Runtime Freeze`（解除 `PROMPT_RUNTIME_ASSET_MISSING`）
> 交付类型：**RUNTIME PACKAGING ONLY — NO SEMANTIC CHANGE**
> 契约基线：`origin/B @ 8aa4d11`（已含 2026-09-15 的 alias conflict filter 与 type-conditioned speaker 判定更新；两份 asset 的 system message 与契约 §8 经逐字比对一致）
> 影响面：`Domain shape change = NO` · `Raw schema breaking change = NO` · `A5.1a/b change = NO` · `Provider change = NO`

## 1. 交付内容

| ID | 交付项 | 位置 | 状态 |
|---|---|---|---|
| B1 | `structure_extract@v0.1` runtime asset | `packages/prompts/structure_extract_v0_1.py` | ✅ |
| B2 | `dialogue_attribute@v0.1` runtime asset | `packages/prompts/dialogue_attribute_v0_1.py` | ✅ |
| B3 | Prompt metadata | 两模块顶部常量 | ✅ |
| B4 | Message builder | 两模块 `build_messages()` | ✅ |
| B5 | Runtime approval | `RUNTIME_STATUS = "APPROVED_FOR_RUNTIME"` | ✅ |
| B6 | Contract tests | `tests/prompts/`（36 条） | ✅ |
| B7 | Handoff 文档 | 本文件 | ✅ |
| B8 | `screenplay_generate` runtime asset | — | ⏸ `DEFERRED_TO_VS1B` |

`packages/prompts/__init__.py` 导出两个模块，便于 `from packages.prompts import structure_extract_v0_1`。

---

## 2. `structure_extract@v0.1`

| 项 | 值 |
|---|---|
| import path | `from packages.prompts import structure_extract_v0_1 as structure_extract` |
| `prompt_id` | `structure_extract` |
| `prompt_version` | `v0.1`（记录口径：`structure_extract@v0.1`） |
| `model_tier` | `fast` |
| `runtime_status` | `APPROVED_FOR_RUNTIME` |
| `PHASE` / `TASK` | `ANALYZE` / `EXTRACT_STRUCTURE` |

### 2.1 签名与输入边界

```python
build_messages(source_spans: list[SourceSpan]) -> list[dict[str, str]]
```

- 只接受 `SourceSpan[]`，返回 `[{"role": "system", ...}, {"role": "user", ...}]`。
- user message 为 §2 payload 的 JSON：`schema_version / document_id / source_spans / local_canon`。
- 每个 span 投影为 `id / chapter_index / paragraph_index / normalized_text` 四项，不额外透传
  `document_id` / `original_text`。
- `document_id` 由输入 span 推导（必须同源）；`local_canon` 本轮固定为空对象结构。
- 输出 span 顺序按 `(chapter_index, paragraph_index)` 排序，**与入参排列无关**。
- 越界输入抛 `ValueError`：空列表 / 混合 `document_id` / 重复 span id。

`build_payload()` 亦为公开函数，评测脚本可直接取结构化 payload。

### 2.2 期望 Raw 输出

`RawStoryStructure`（structure-only）：`{ schema_version, characters[], scenes[], unresolved[] }`，
定义以 `notes/prompts/structure_extract_v0.1.md` §3 为唯一来源。

本模块**不定义** raw 模型，也不生成任何 canonical ID —— `char:` / `scene:` 全部由 A5.1a 分配。

---

## 3. `dialogue_attribute@v0.1`

| 项 | 值 |
|---|---|
| import path | `from packages.prompts import dialogue_attribute_v0_1 as dialogue_attribute` |
| `prompt_id` | `dialogue_attribute` |
| `prompt_version` | `v0.1`（记录口径：`dialogue_attribute@v0.1`） |
| `model_tier` | `fast` |
| `runtime_status` | `APPROVED_FOR_RUNTIME` |
| `PHASE` / `TASK` | `ANALYZE` / `ATTRIBUTE_DIALOGUE`（与 `notes/agent.md` §6 运行日志口径一致） |

### 3.1 签名与输入边界

```python
build_messages(
    scene: Scene,
    cast_characters: list[Character],
    source_spans: list[SourceSpan],
) -> list[dict[str, str]]
```

- **一次一个场景**，逐场调用。Scene 关联来自调用上下文，输出不携带任何 linkage 字段。
- user message 为 §2 payload 的 JSON：`schema_version / scene / cast / source_spans`。
- `scene` 投影为 `scene_id / location / time_of_day / summary / beats`；
  `time_of_day` 序列化为枚举值字符串（如 `DAY`），无值为 `null`。
- `cast` 投影为 `character_id / canonical_name / aliases`，按 `character_id` 排序。
- 越界输入抛 `ValueError`：
  - span 不在 `scene.source_span_ids` 内 → 只允许使用当前 Scene 的 span；
  - cast 多传（不在 `scene.cast_ids` 内）→ 模型只能在合法集合里挑，B 侧提前保证集合正确；
  - **cast 少传（未完整覆盖 `scene.cast_ids`）→ 同样拒绝**。cast 必须与 `scene.cast_ids`
    一一对应（含 `char:proj_golden:0012` 这类无名角色实体）：缺项会让模型无法指认确实在场的
    实体，台词会静默退化成 `UNKNOWN`，这种质量损失不能没有护栏；
  - 空 span 列表 / 重复 span id。

### 3.2 期望 Raw 输出

`RawDialogueSet = { schema_version, lines: RawDialogueLine[] }`，定义以
`notes/prompts/dialogue_attribute_v0.1.md` §3 为唯一来源。

`speaker_id` 语义：**`scene.cast_ids` 内的 canonical Character ID，或 `null`**。
`reasoning` / `alternative_speakers` / `review_reason` 为 raw-only，由 A5.1b 在转 canonical 前剥离。

---

## 4. 职责分界

```text
B owns : Prompt semantics + runtime message construction
         （本文件与 packages/prompts/**）

A owns : canonical normalization（A5.1a / A5.1b）+ orchestration
         （canonical ID 分配、Scene 区间展开、cast 解析、REVIEW routing）

C owns : Provider transport / retries / logging / runtime infrastructure
         （超时、repair、token 计量、成本、调用日志）
```

调用链：

```text
build_messages()
→ Provider.generate_json()
→ Raw adapter validation
→ A5.1a / A5.1b
```

B 侧**不**调用 Provider、不读取 API key、不发起网络请求；两模块均无 transport 依赖，
并有测试固定这一点（`test_no_network_no_api_key_no_provider`、
`test_module_has_no_transport_imports`）。

---

## 5. 本轮范围外的已知缺口（仅登记，本 PR 内不变更）

以下事项**均为本轮刻意排除**，列此以避免后续误解为遗漏。它们属于 Prompt 语义变更或跨成员范围，
按交付清单 §8 §12 应在 VS1A 首轮真实运行之后再处理。

| # | 缺口 | 归属 | 说明 |
|---|---|---|---|
| G-1 | `temperature` 声明值与实际执行不一致 | **C**（transport） | 两份 Prompt 文档元数据声明 `temperature = 0.1`，但 `packages/infra/llm.py` 的调用只传 `model` + `messages`，全仓库无任何采样参数透传，实际走 API 默认值。B 已在文档中标注该差异，**不在本轮修改 Provider** |
| G-2 | 场景区间「覆盖全部输入 span」无校验兜底 | B（评测侧先行）/ A（长期位置） | §4 规则要求覆盖全部输入 span，但 Pydantic 只校验字段结构，漏段输出会静默通过 `RawStoryStructure` 校验。本轮不加校验器 |
| G-3 | 场景切分粒度未受约束 | B（下一轮 Prompt 迭代） | §4 只要求「连续、互不重叠、覆盖全部 span」，未约束粒度。替代模型实测倾向过度切分。属实质 Prompt 行为变更，不得在本 PR 静默改 `v0.1` |
| G-4 | `confidence` 阈值 0.70 未标定 | B（下一轮） | 阈值需依据真实模型分布重定 |
| G-5 | `failure_cases_v0.1.md` §5 空置 | B（下一轮） | 待正式模型运行后回填 |
| G-6 | 评测口径需分布化 | B（评测设计） | 结构化长序列生成的输出存在波动，单次指标不具备判定力 |

> G-1 至 G-6 均**未**在本 PR 内引入任何代码或契约变更。

---

## 6. 验收对照（交付清单 §11）

| 检查项 | 状态 |
|---|---|
| `structure_extract` runtime asset | ✅ |
| `dialogue_attribute` runtime asset | ✅ |
| `runtime_status = APPROVED_FOR_RUNTIME` | ✅ |
| prompt IDs / versions 正确 | ✅ |
| `model_tier` 合法（复用 C 的 `ModelTier`） | ✅ |
| `build_messages` deterministic | ✅（同输入恒等，且与入参排列无关） |
| structure raw contract unchanged | ✅ |
| dialogue raw contract unchanged | ✅ |
| `speaker_id` 语义 = cast ID 或 null | ✅（未改动，仅回显调用方给出的 cast） |
| scene association = invocation context | ✅（输出无 linkage 字段） |
| Provider call = 0 / Domain change = 0 / A5.1 change = 0 / C·D production change = 0 | ✅ |
| tests PASS | ✅ 36 条（B 侧契约测试；全仓库 189 passed） |

达成后状态：`B_PROMPT_RUNTIME_ASSETS_READY`

```text
structure_extract@v0.1    = APPROVED_FOR_RUNTIME
dialogue_attribute@v0.1   = APPROVED_FOR_RUNTIME
screenplay_generate@v0.1  = DEFERRED_TO_VS1B
```
