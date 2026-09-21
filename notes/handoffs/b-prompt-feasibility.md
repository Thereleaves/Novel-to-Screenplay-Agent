# B Handoff: Structure Prompt-only Feasibility Review

> Owner: B — AI / Evaluation
>
> Review date: 2026-09-20
>
> Code baseline: `origin/main@8001ad4ab1eb6b8093da355afe8feeeec496be8f`
>
> Evidence snapshot: `origin/codex/structure-extract-v02-experiment@294431855f7cbf016adc6e87dc058d49ad19d8f6`
>
> Decision: **`STOP_PROMPT_ONLY`**

## 1. Scope and decision meaning

This is an offline architecture review of the frozen `structure_extract@v0.2` experiment. Provider calls
were `0`; no API key was read; no Prompt, schema, normalizer, production code, Golden fixture, or global
project-state document was changed.

`STOP_PROMPT_ONLY` means:

- do not add more rules to v0.2, create v0.3, or spend more Provider calls trying to make Prompt text alone
  satisfy all structure gates;
- do not wire v0.2 into VS1A or replace the approved v0.1 runtime asset;
- keep Prompt engineering as a bounded semantic-candidate aid after deterministic validation, runtime limits,
  and Human Review responsibilities are explicit;
- reopen Prompt experimentation only with a new hypothesis, a broader evaluation set, and a design that does
  not require the model to enforce deterministic referential invariants.

This decision is not a claim that Prompt quality cannot improve. It is a decision that further Prompt-only
iteration has insufficient expected value for the current P0 milestone.

## 2. Evidence reviewed

The review used only repository evidence from the frozen snapshot:

- v0.1 and v0.2 Prompt contracts and runtime message builders;
- the safe evaluator, normalization failure classifier, truncation diagnostics, and synthetic tests;
- the frozen experiment log and its safe aggregate Provider results;
- `RawStoryStructure` and `normalize_structure_core()` contracts;
- Golden annotation errata and registered failure cases.

### 2.1 Quality evidence

| Evidence | Character F1 | Alias F1 | Scene F1 | Reliability note |
|---|---:|---:|---:|---|
| v0.1 initial Official run | 0.667 | 0.186 | 0.333 | One quality sample; all gates failed |
| v0.2 initial Official run | 0.609 | 0.529 | 0.667 | One quality sample; all gates failed |
| v0.2 fixed-parameter quality runs | mean 0.549, range 0.538–0.560 | mean 0.507, range 0.500–0.514 | 1.000 in both | Only 2 of 3 runs normalized |

Frozen gates are Character `>= 0.85`, Alias `>= 0.85`, and Scene Boundary `>= 0.75`. Scene segmentation
responded positively to the production-level scene wording, but Character and Alias remained far below their
gates. The initial v0.1 to v0.2 change also traded a Character regression for Alias and Scene improvement.

### 2.2 Completion and normalization stability

- In the fixed-parameter three-run comparison, v0.1 produced `0/3` quality runs: two ended at the 8192-token
  limit and one produced Raw-valid output that failed normalization.
- v0.2 completed all three requests, but only `2/3` normalized successfully.
- Later v0.1 diagnostics reproduced Raw-valid normalization failures. The safely classified case was
  `ALIAS_CONFLICT_CANDIDATE_INVALID`, with one uniquely grounded candidate and one zero-match candidate.
- Historical raw responses were intentionally discarded, so earlier failures cannot be retrospectively
  reclassified. This limits root-cause counts but does not change the observed pass-rate instability.

### 2.3 Alias-conflict guard sequence

Successive Prompt-only guards moved the failure rather than closing it:

1. Candidate-grounding wording produced normalization PASS but no conflict, so the target path was not
   exercised.
2. A conflict-recall guard produced one conflict, but one candidate matched multiple RawCharacters and
   normalization failed.
3. An owner-table self-check produced normalization PASS but omitted the known conflict, so the predeclared
   owner-table gate failed with `CONFLICT_RECALL_FAIL`.

The observed sequence was therefore `zero-match -> conflict omission -> multi-match -> conflict omission`.
It demonstrates interaction and compliance variance between recall, entity grouping, alias ownership, and
candidate grounding. Adding another natural-language guard is unlikely to provide a software invariant.

### 2.4 Marginal value

v0.2 increased the schema-injected prompt from 16,064 prompt tokens in v0.1 diagnostics to 16,734 tokens in
the final owner-table diagnostic, while the Character/Alias gates remained unmet and conflict behavior stayed
unstable. The Scene improvement is useful evidence that concise semantic criteria can help, but it does not
justify continuing the whole extraction contract as a Prompt-only control problem.

## 3. Responsibility split

### 3.1 Prompt can guide, but not guarantee

These remain legitimate Prompt responsibilities:

- explain production-level Scene boundaries and discourage micro-scenes;
- ask for text-grounded canonical mentions, unnamed continuing participants, and whole-chapter alias recall;
- ask the model to surface ambiguity rather than silently choose an owner;
- request concise, schema-shaped semantic candidates and calibrated uncertainty.

The v0.2 Scene result indicates that semantic framing can materially improve a model prior. These rules may be
reused as evidence in a future bounded experiment, but current results do not support another Prompt-only
iteration.

### 3.2 Deterministic resolution must own invariants

Owner: **A — Agent / Deterministic Core**.

The following are exact, testable properties and must not depend on model self-checking:

- SourceSpan existence, ordered scene boundaries, non-overlap, gapless full coverage, and evidence staying
  inside a scene boundary;
- duplicate normalized mentions and alias ownership cardinality;
- conflict-alias filtering before canonical materialization;
- exact candidate-to-character owner count and minimum distinct-entity count;
- canonical cast/reference integrity and routing invalid or ambiguous outputs to review;
- deterministic IDs and downstream cross-object consistency.

The existing normalizer already enforces much of this boundary. A should decide whether invalid model
candidates should continue to hard-fail, be deterministically reconstructed only when evidence is exact, or be
converted to a typed Human Review fact. No fuzzy or silent ownership fallback is recommended.

### 3.3 Schema changes are optional and require A review

Owner: **A — Shared Contract**, with **B** supplying semantic requirements.

The current JSON schema can require two candidate strings but cannot state that each string uniquely references
one member of `characters[]` or that two candidates reference distinct entities. A future typed reference or
raw-local identifier could make that relationship structurally expressible, but this would be a shared-contract
change and is not required merely to stop Prompt-only work. It must not be introduced inside the frozen v0.2
experiment.

### 3.4 Runtime must own bounded completion

Owner: **C — Provider / Runtime**.

C should own output-token limits, `finish_reason=length`, timeout/retry policy, structured-output capability,
thinking/reasoning controls, streaming consistency, and safe usage/error telemetry. A Prompt may request
brevity, but the v0.1 length failures are transport/runtime outcomes and must remain observable and fail closed.
No partial structure should reach canonical normalization.

### 3.5 Human Review must own real ambiguity

Owner: **A** for workflow and correction propagation; **D** for review UX; **B** for evaluation semantics.

Human Review should resolve:

- the same surface form referring to multiple entities in different contexts;
- identity decisions for unnamed or weakly grounded participants;
- genuinely ambiguous cast/speaker ownership;
- semantic Scene boundaries for which the source does not provide a decisive production-level transition.

These cases need source evidence and context. They should not be forced into a globally unique alias simply to
make normalization pass.

### 3.6 Evaluation remains B-owned

B should preserve the safe evaluator and frozen gates, distinguish schema/normalization success from semantic
quality, and avoid approving a Prompt from one successful run. Any future evaluation should use multiple
rights-safe chapters and predeclared run counts, report failure rates as well as quality metrics, and compare a
specific architecture hypothesis rather than continue open-ended rule accumulation.

## 4. Failure ownership matrix

| Failure class | Primary owner | Required handling |
|---|---|---|
| Scene micro-segmentation / semantic boundary prior | B Prompt, then Human Review | Preserve concise scene criteria; review genuine ambiguity |
| Character or alias recall/precision | B evaluation + Human Review | Measure on broader data; do not promote v0.2 on current evidence |
| Unknown span, reversed/out-of-range boundary, gap/overlap/coverage | A deterministic core | Exact validation; reject or route a typed issue |
| Duplicate mention / alias owner collision | A deterministic core | Exact normalized owner map; filter conflicts before materialization |
| Invalid conflict candidate cardinality | A deterministic core | Validate or deterministically rebuild only from exact owners; otherwise review |
| Candidate referential shape cannot be expressed | A shared contract | Consider a typed reference only through contract review |
| True cross-context alias conflict | A workflow + D Human Review | Preserve evidence and let a person resolve context-specific ownership |
| Length, timeout, thinking, response-format behavior | C runtime | Bounded output, explicit failure status, no partial artifact |
| Model output variance / quality gate evidence | B evaluation | Multi-run, multi-document, predeclared evaluation |

## 5. Recommended integration action

1. Keep `structure_extract@v0.1` as the currently approved runtime asset; do not interpret this review as a
   quality approval of v0.1.
2. Keep the v0.2 branch as a reproducible experimental evidence snapshot only.
3. Proceed with A3 deterministic validation and C runtime bounding independently of further Prompt work.
4. Route unresolved alias/entity decisions through the existing Human Review/correction path.
5. After those layers are integrated, A may authorize a new, bounded architecture-level evaluation. Until
   then, there should be no v0.3 and no additional Provider diagnostic for this experiment.

## 6. Limits and blockers

There is no blocker to the `STOP_PROMPT_ONLY` decision. Evidence limitations are:

- quality evidence comes from one Golden chapter;
- the fixed-parameter v0.1 comparison had no normalizable quality run, so it is not a complete paired quality
  estimate;
- discarded raw responses prevent retrospective classification of historical failures;
- v0.2 was never production-integrated, which is intentional.

These limits argue against a production Prompt upgrade. They do not justify more rule accumulation before the
deterministic/runtime/Human Review split is implemented.

## 7. Contract and repository impact

- Shared contract change: **NO**
- Production runtime change: **NO**
- Provider calls: **0**
- Prompt/schema/normalizer change: **NO**
- Global state documents changed: **NO**
- New handoff: `notes/handoffs/b-prompt-feasibility.md`
