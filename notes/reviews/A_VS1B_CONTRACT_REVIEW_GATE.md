# A Review Gate — VS1B `adapt_scene`

> Owner: A — Agent / Shared Contract / Integration
>
> Baseline: `origin/main@fd66b7294aea348e2b35adbb01b28fd12319f791`
>
> Status: `BLOCKING_CHANGE_REQUIRED / WAITING_FOR_B_RUNTIME_ASSET`
>
> Scope: offline contract review only; Provider calls = 0

## 1. Reviewed baseline

The current repository contains the design document `screenplay_generate@v0.1`, but no importable
`packages/prompts/screenplay_generate_v0_1.py`, no `build_messages()` implementation and no Prompt contract
tests. The document is still marked `DRAFT_FOR_REVIEW`; B's previous runtime handoff explicitly records this
asset as `DEFERRED_TO_VS1B`.

No Domain change is required for VS1B. `ScreenplayScene`, `ScreenplayBlock`, `Task.ADAPT_SCENE`, deterministic
block IDs and A3 validators already exist. The missing layer is:

```text
reviewed canonical Scene/Dialogue/Character/SourceSpan context
  → B runtime message builder
  → C Provider.generate_json()
  → strict raw screenplay scene
  → A deterministic normalization
  → canonical ScreenplayScene
  → A3 reference/evidence validation
```

## 2. Blocking finding: pause behavior belongs before the Provider

The draft asks the model to return `blocks=[]` and explain a pause in `reasoning`. That is not a valid stable
contract:

- `RawScreenplayScene` has no scene-level `reasoning`, `status` or typed pause field;
- `blocks=[]` cannot distinguish review pause from model omission or malformed output;
- the documented condition only pauses for `flagged=true` plus `speaker_id=null`, but a PENDING line with a
  proposed non-null speaker still requires Human Review;
- calling a model when `AgentState.pending_review_ids` is non-empty wastes a call and weakens the existing
  deterministic REVIEW → ADAPT transition.

A's required behavior is therefore:

```text
any current-scene DialogueLine.review_status == PENDING
or any current-scene review ID remains in AgentState.pending_review_ids
  → keep/return REVIEW + WAITING_REVIEW
  → ADAPT_SCENE = NOT_RUN
  → Provider calls = 0
```

This pause is an orchestration outcome, not model output and not a `CanonicalScreenplay` artifact. B's runtime
asset must reject unresolved input locally and remove the instruction asking the model to manufacture an empty
scene. No shared Domain field is added.

## 3. B runtime-asset acceptance gate

B's delivery must provide:

```python
PROMPT_ID = "screenplay_generate"
PROMPT_VERSION = "v0.1"
MODEL_TIER = "quality"
PHASE = Phase.ADAPT
TASK = Task.ADAPT_SCENE
RUNTIME_STATUS = "APPROVED_FOR_RUNTIME"

build_messages(
    scene: Scene,
    cast_characters: list[Character],
    dialogues: list[DialogueLine],
    source_spans: list[SourceSpan],
    *,
    target_format: str,
) -> list[dict[str, str]]
```

Exact signature details may differ only with an explicit impact note. The builder must fail locally for:

- empty, duplicate, unknown or cross-scene SourceSpan input;
- incomplete or extra cast relative to `Scene.cast_ids`;
- dialogue from another scene;
- a PENDING dialogue, UNKNOWN speaker, missing CHARACTER `speaker_id`, or speaker outside the Scene cast;
- duplicate dialogue IDs;
- mixed project/scene context or blank target format.

The payload must use canonical IDs from the invocation context. It must not create block IDs, a second Scene,
correction rules or review decisions. Message construction must be deterministic, offline and free of Provider,
network, environment-key and filesystem reads.

## 4. Raw-to-canonical normalization gate

A will own strict raw models and normalization after B freezes the runtime asset. The minimum invariants are:

1. Raw block and transformation values are strict enums, not arbitrary strings.
2. `source_scene_id` exactly equals the invocation Scene ID; raw output is not a second scene authority.
3. A ready result has at least one block and begins with `SCENE_HEADING`; an empty result hard-fails.
4. Canonical ScreenplayScene and block IDs are assigned deterministically by A; the model supplies no IDs.
5. Every DIALOGUE block has a unique known input `line_id`, a non-empty `speaker_id`, and the same speaker as
   that reviewed DialogueLine; the speaker is in `Scene.cast_ids`.
6. Every evidence reference exists and is inside the invocation Scene. Duplicate/unknown/out-of-scene spans
   hard-fail.
7. Evidence-free blocks are allowed only for `ADDITION` with non-blank rationale.
8. `reasoning` is raw-only and is removed before Domain materialization.
9. The normalizer does not call a Provider, perform fuzzy repair or mutate its inputs.
10. The resulting scene passes A3 reference and evidence validation before entering CanonicalScreenplay.

Whether every reviewed input dialogue must appear exactly once is intentionally left for B to state as a
semantic requirement. Duplicate or unknown line references are already a hard deterministic failure; omission
policy must be explicit before runtime approval.

## 5. Required synthetic tests

### B-owned tests

- metadata and import/export contract;
- deterministic payload/message order;
- exact Scene spans and exact cast coverage;
- PENDING/non-canonical dialogue rejected before Provider;
- no source text, Prompt or schema is printed;
- no transport import, API key read or Provider call.

### A-owned tests after B delivery

- valid raw scene → deterministic canonical IDs and Domain-valid blocks;
- empty blocks, wrong source scene, unknown line, duplicate line, speaker drift and cast drift rejected;
- unknown/duplicate/cross-scene evidence rejected;
- evidence-free non-ADDITION and ADDITION without rationale rejected;
- raw reasoning stripped;
- unresolved review produces `ADAPT_SCENE NOT_RUN` and zero Provider calls;
- canonical output passes `validate_references()` and `validate_evidence_integrity()`.

## 6. Merge and Provider gate

VS1B cannot enter implementation or Provider diagnostic until all conditions hold:

- B runtime asset and synthetic tests are present;
- B explicitly resolves dialogue-omission semantics;
- the pre-Provider REVIEW gate is accepted;
- A raw-normalization tests pass;
- no Domain/OpenAPI/storage breaking change is introduced;
- full Python and unified CI gates pass.

After contract closure, exactly one bounded fake-first VS1B integration should be implemented. A real Provider
call remains separately authorized and must not be bundled into the contract PR.
