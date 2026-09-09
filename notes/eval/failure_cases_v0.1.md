# B1-4 第一轮 Failure Cases（v0.1 · 骨架版）

> Owner: B · 日期: 2026-09-09
> **状态声明：本文档目前不含任何"真实模型失败案例"。
> 现在交付的是：组长要求的 7 类案例的**记录骨架** + 标注阶段**预登记的难点观察清单**
> 首轮运行完成后本文档升 v0.2，替换为真实 case。

## 格式约定（组长 §B1-4）

```text
case         案例编号 + 一句话描述
expected     标注的标准答案（引用 annotated_snippets_v0.1.json 的具体条目）
actual       模型实际输出（待首轮运行）
reason guess 初步归因
possible fix 候选修复（prompt 措辞 / few-shot / 参数）
```

## 预登记观察清单（expected 已就位，actual 待填）

| #    | 预期失败模式                                     | 对应组长分类                  | expected 出处                                         | 状态       |
| ---- | ------------------------------------------ | ----------------------- | --------------------------------------------------- | -------- |
| F-01 | 把绰号/署名「月亮兔」「月亮兔子」抽成对白                      | source evidence 丢失（负样本） | snip-01/01 `non_dialogue_quotes`                    | 待 actual |
| F-02 | 把拟声词「啪答」「哼」「嗯」抽成 DialogueLine              | source evidence 丢失（负样本） | snip-03/08/09/10 `non_dialogue_quotes`              | 待 actual |
| F-03 | 「一位亲戚」「年轻女子」等不可识别说话人被强行指派给已知角色             | speaker 判断错误            | snip-04 局部段 15 / snip-05 局部段 70（PENDING, conf 0.50） | 待 actual |
| F-04 | 三名未具名闯空门者（男子A/B/C）被合并成一个角色                 | alias 合并错误              | snip-10 全段（8 条 PENDING）                             | 待 actual |
| F-05 | snip-08 中「男人」未识别为贵之（全书唯一全篇不点名的已知角色）        | alias 合并错误              | snip-08 角色表                                         | 待 actual |
| F-06 | snip-07 局部段 45 内心独白「少骗人了」被当成说出口的台词         | speaker 判断错误（E5）        | snip-07 `dialogues` E5 条目                           | 待 actual |
| F-07 | snip-03 被打断的对白「但是──」被补全或丢弃                 | speaker 判断错误            | snip-03 局部段 36                                      | 待 actual |
| F-08 | snip-03/04/05/07/08 场景边界切分位置与标注不一致（过早/过晚）  | scene split 过度 / 不足     | 各片段 `scenes`                                        | 待 actual |
| F-09 | 一段双引号对话（snip-01 局部段 55 翔太+幸平）被拆错说话人        | speaker 判断错误            | snip-01 `MULTI` 段                                   | 待 actual |
| F-10 | 「」直角引号未被识别（Golden Chapter 用 ""，两套语料引号风格不同） | speaker 判断错误            | 全部 10 条片段                                           | 待 actual |
|      |                                            |                         |                                                     |          |

## 真实案例回填区（首轮运行后填充）

（空——等待经 C 的 ProviderAdapter 完成第一次 DeepSeek 运行）

## 覆盖缺口登记

组长 §B1-1 建议的 10 类片段中，**第 7 类「narration → visualizable action」当前无专设片段**
（现有 10 条的叙述段落均含可视觉化动作，但没有以"动作描写为主、对白极少"的专测条目）。
处理建议：v0.2 换片段时以"动作段落改写 screenplay ACTION block"为焦点补 1 条，
或在 B1-3 screenplay_generate 的回归 fixture 中覆盖。待与组长确认取舍。
