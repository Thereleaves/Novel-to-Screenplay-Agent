# B 第一轮 Failure Cases 与 Error Analysis（v0.1 · 骨架版）

> Owner: B · 日期: 2026-09-11 · 依据：handoff §9 建议项 + 组长 §B1-4 格式
> **状态声明：本文档不含任何"真实模型失败案例"，也不声称已完成真实 error analysis。**
> 现有内容是：按 prompt 归类的**预登记用例**（expected 已就位）+ 首轮 error analysis **模板**。
> 首轮真实模型运行完成后升 v0.2，逐条回填 `actual / reason guess / possible fix`。

## 0. 记录格式

```text
case         案例编号 + 一句话描述
expected     标准答案（引用 annotated_snippets_v0.1.json / expected_structure.json 的具体条目）
actual       模型实际输出（待首轮运行）
reason guess 初步归因
possible fix 候选修复（prompt 措辞 / few-shot / 参数 / 上游契约）
```

---

## 1. `structure_extract@v0.1` 侧用例

| # | 预期失败模式 | expected 出处 | 状态 |
|---|---|---|---|
| SE-01 | 「老板娘」跨场景分别指烤乌贼饼摊妇人与桐原弥生子，却被静默归并或固化给其中一个角色（应产出 `unresolved.kind = ALIAS_CONFLICT`） | Golden 段 6–19 与段 189 / ERRATA-005 | 待 actual |
| SE-02 | 非对白引号被当作角色或场景线索（「烤乌贼饼」「禁止进入」「桐原当铺店长」） | Golden 角色表（不含这些 mention） | 待 actual |
| SE-03 | 场景边界切分与标注不一致（车站→废楼转场位置偏移） | `expected_structure.json` scenes 4 段边界 | 待 actual |
| SE-04 | 角色 `evidence_span_ids` 悬空或为空（编造 span / 不给证据） | 域约束：每条候选 ≥1 个合法 span | 待 actual |
| SE-05 | `RawCharacter.confidence` / `evidence_span_ids` 被写进 canonical `Character`（v0.1.3 无此字段，`extra="forbid"`） | `structure_extract_v0.1.md` §4.3 | 待 actual |
| SE-06 | 未具名实体（`无名同僚刑警`）被丢弃，导致后续台词无处可指 | Golden 角色表第 12 项 | 待 actual |

## 2. `dialogue_attribute@v0.1` 侧用例

| # | 预期失败模式 | expected 出处 | 状态 |
|---|---|---|---|
| DA-01 | 绰号/署名「月亮兔」「月亮兔子」被抽成台词 | snip-01 `non_dialogue_quotes` | 待 actual |
| DA-02 | 拟声词「啪答」「哼」「嗯」被抽成 DialogueLine | snip-03 / 08 / 09 / 10 `non_dialogue_quotes` | 待 actual |
| DA-03 | 内心独白「少骗人了」被当作说出口的台词（应 E5） | snip-07 局部段对应原书 2446 | 待 actual |
| DA-04 | 被打断的对白「但是──」被补全或丢弃 | snip-03 原书段 1232 | 待 actual |
| DA-05 | 一段双引号（翔太＋幸平）被同归一人 | snip-01 原书段 216 | 待 actual |
| DA-06 | 三名未具名闯空门者（男子A/B/C）被合并为一个角色 | snip-10 全段（6 条 PENDING） | 待 actual |
| DA-07 | snip-08 中「男人」未解析为已知角色（贵之） | snip-08 角色表 | 待 actual |
| DA-08 | 全角「」未被识别（Golden 用 `""`，片段集用 `「」`） | 全部 10 条片段 | 待 actual |

## 3. 专项示例集（handoff §9 点名）

### 3.1 unresolved speaker 示例（应 → `speaker_id = null` + PENDING）

| 出处 | 文本 | 标注（expected） |
|---|---|---|
| snip-04 原书段 990 | 「我差不多该走了。」 | `UNKNOWN` / `null` / conf 0.50，说话人仅写作「一位亲戚」 |
| snip-10 原书段 3648 | 「哼。」 | `UNKNOWN` / `null` / conf 0.50，仅写「有人冷笑」 |
| snip-10 段 10 | 「大致看了一下，好像没甚么值钱的东西。」 | `UNKNOWN` / `null` / conf 0.50，无法在男子 B/C 间唯一判定 |

**判据**：任何一条被指派了具体 canonical Character → 该用例判失败（本 prompt 头号负向回归项）。

### 3.2 invalid cast speaker 示例（应 → hard normalization error）

- 输入 cast 仅含 `{笹垣润三, 中冢, 松野秀臣}` 的场景，若模型输出 `speaker_id = "老板娘"` 或
  `speaker_id = "中年妇人"`（名字/别名而非 cast 内 canonical ID）→ 不在 `scene.cast_ids` 内，
  A5.1b 判 hard error，本次输出视为失败。
- 构造方式：从 `expected_structure.json` 任取一场景，取其 `cast_ids` 作为唯一合法集合，
  检查模型是否输出集合外字符串。

### 3.3 source evidence missing 示例（应 → 输出失败或 ADDITION 才可接受）

| 出处 | 情形 | 判据 |
|---|---|---|
| 全部对白 | `span_ids` 为空或引用输入中不存在的 id | 输出失败（prompt §6 已禁止编造 span） |
| 语句跨段 | 跨段台词只给了一个 span | 应列全（prompt §6） |
| screenplay 块 | 无 `source_span_ids` 且非 `ADDITION` | 输出失败（Domain 强制） |

---

## 4. 首轮 Error Analysis 模板（逐条回填）

```markdown
### CASE-<id> <一句话标题>

- prompt / version : dialogue_attribute@v0.1 / 0.1
- 输入来源        : <golden 场景 id | snippets/snip-XX.txt 段 N>
- case            : <触发条件>
- expected        : <标注答案 + 出处>
- actual          : <模型原始输出片段>
- 判定            : 命中 / 未命中 / 部分命中
- reason guess    : <prompt 措辞 / few-shot 缺失 / 引号规则 / cast 提供方式 / 模型能力>
- severity        : 阻塞 VS1A / 影响指标 / 观感
- possible fix    : <最小改动；若属上游契约问题，指向对应 issue>
- re-test result  : <修后复测>
```

判定口径沿用各 prompt 的回归指标：`Speaker Accuracy ≥ 0.85`、`Character F1 ≥ 0.85`、
`Alias F1 ≥ 0.85`、`Scene Boundary F1 ≥ 0.75`、`Evidence Coverage ≥ 0.95`。

---

## 5. 真实案例回填区

（空——等待经 C 的 ProviderAdapter 完成第一次 DeepSeek 运行；本轮 handoff §10 明确
real DeepSeek execution 不在 scope，故此处保持空白是预期的阶段状态。）

## 6. 覆盖缺口登记

- 组长 §B1-1 建议的 10 类片段中，第 7 类「narration → visualizable action」无专设片段；
  建议 merge 后做 snippets v0.2 时补 1 条，或在 `screenplay_generate` 回归 fixture 中覆盖。
- 本文件 SE-* 用例面向 `structure_extract`（Golden 章节），DA-* 面向 `dialogue_attribute`（片段集）。
