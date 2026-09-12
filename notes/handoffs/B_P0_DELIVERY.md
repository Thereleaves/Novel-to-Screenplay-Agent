# B 的 P0 交付物（AI / Evaluation）

> Owner: B · Domain Contract v0.1.3 · 2026-09-09
> 目录与文件名严格按组长《B 当前阶段需求清单（P0 Vertical Slice）》§7 建议，可直接拷入仓库根目录。
> 交付范围 = 第一批（B0-1/B0-2/B0-3，已齐）+ 第二批（B1-1/B1-2/B1-3/B1-4）。

## 目录

```text
notes/fixtures/golden/
├── golden_chapter.txt        B0-1 Golden Chapter（《白夜行》第一章，6,672 汉字）
├── spans.json                219 条 SourceSpan（由 C 的 parser 以文件名 golden_chapter.txt 生成）
└── expected_structure.json   B0-2 expected StoryStructure，已过 Domain 校验
notes/prompts/
├── structure_extract_v0.1.md   B0-3（第一批）
├── dialogue_attribute_v0.1.md  B1-2
└── screenplay_generate_v0.1.md B1-3
notes/eval/
├── annotated_snippets_v0.1.json  B1-1（含 input_text / notes / label_definitions，自足）
├── failure_cases_v0.1.md         B1-4（骨架版，真实案例待首轮模型运行后回填，见文内声明）
└── snippets/
    ├── snip-01..10.txt           10 条片段原文，每个片段一个文件
    └── spans.json                各片段 SourceSpan（按 document_id 归组）
```

## 关键事实（联调基准）

| 项                           | 值                                                                  |
| --------------------------- | ------------------------------------------------------------------ |
| `document_id`               | `golden_chapter_txt_c95c85b9`                                      |
| `project_id` / `chapter_id` | `proj_golden` / `chapter:proj_golden:0001`                         |
| SourceSpan                  | 219 条，`src:golden_chapter_txt_c95c85b9:0:{n}`，0-based              |
| 字符 / 汉字                     | 8,344 / 6,672                                                      |
| 场景 / 角色                     | 4 / 12（含 1 个文中无名实体）                                                |
| 对白                          | 173 条，E1 74 / E2 17 / E3 82；UNKNOWN 0 条，PENDING 3 条              |
| 校验                          | `StoryStructure.model_validate` 通过；392 条 span 引用全部可解析；219/219 场景覆盖 |

**复现 span**：用 C 的 `packages.infra.parsing.parse_text` 以 `filename="golden_chapter.txt"` 解析
`golden_chapter.txt` 即得（document_id = slug + sha256(正文)[:8]，正文一字未改）。

## 与组长需求的逐项对账

| 组长条目 | 状态 |
|---|---|
| B0-1 Golden Chapter | ✅ 已交。⚠ 6,672 汉字超出建议区间 4,000–6,000 约 11%：改文本会使 document_id 与全部 span id 作废，建议豁免并保持固化 |
| B0-2 expected_structure.json | ✅ schema_version="0.1"，Character/Scene/Dialogue 齐全，含 3 个 review candidate（人工复核后仍为 3 条），span 引用完整 |
| B0-3 structure_extract@v0.1 | ✅ `notes/prompts/structure_extract_v0.1.md` |
| B1-1 10 annotated snippets | ✅ 10 类建议覆盖 9 类，第 7 类（narration→visualizable action）无专设片段，已在 failure_cases 文档登记取舍建议 |
| B1-2 dialogue_attribute@v0.1 | ✅ |
| B1-3 screenplay_generate@v0.1 | ✅ |
| B1-4 failure cases | ⚠ 骨架版已交（10 条预登记难点 + 7 类骨架）。**真实失败案例必须等首轮 DeepSeek 运行**，无法提前伪造 |

## 校验结果

- Golden：Domain 校验通过、span 引用 392/392 可解析、场景覆盖 219/219；canonical aliases
  唯一。跨场景称呼 `老板娘` 保留为 raw `ALIAS_CONFLICT` 回归样本，不固化给任一 canonical
  Character（见 `annotation_errata.md` ERRATA-005）
- 片段集：493 条对白 span 引用全部可解析、说话人全部在角色表内、场景区间合法、0 错误
- 负样本：11 条非对白引号登记在 `non_dialogue_quotes`（评测精确率用，误抽计 FP）

## 待组长确认

1. **Golden Chapter 字数豁免**（6,672 vs 建议 ≤6,000）
2. 片段第 7 类覆盖缺口取哪种补法（见 failure_cases 文档末节）
