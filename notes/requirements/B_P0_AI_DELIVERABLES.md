# B P0 AI Deliverables

> Owner: B — AI / Evaluation  
> Issued by: A — Tech Lead / Agent & Integration  
> Status: `REQUIREMENTS_ISSUED / DELIVERY_PENDING`  
> Date: 2026-09-08

## 1. Purpose

This handoff defines the minimum B-owned inputs required for the first P0 vertical slice. The AI
Semantic Contract Matrix is `COMPLETE`; B should now deliver fixtures, prompts, annotations, and
evaluation assets against Domain Contract v0.1.2 instead of reopening broad schema expansion.

## 2. Required deliverables

### 2.1 Golden Chapter

- One rights-safe Chinese novel chapter, preferably 3,000–10,000 Chinese characters.
- Stable file/name and immutable raw text for the first integration cycle.
- At least one character alias and one ambiguous or low-confidence speaker case.
- Enough content to produce multiple scenes and one canonical screenplay scene.

### 2.2 Expected `structure.json`

- A complete `StoryStructure` JSON fixture for the Golden Chapter.
- Must validate with the current `packages.domain.StoryStructure` model.
- Every entity and reference must satisfy Domain v0.1.2 invariants.
- The fixture is the shared mock/regression source for A, C, and D.

### 2.3 Ten annotated snippets

- Ten representative source snippets with expected character, alias, scene-boundary, dialogue,
  speaker, confidence, and evidence labels as applicable.
- Include both ordinary cases and ambiguity/error cases.
- Keep annotation guidance and label meaning versioned beside the data.

### 2.4 Prompt contracts

B must publish these three versioned prompt contracts:

1. `structure_extract@v0.1`
2. `dialogue_attribute@v0.1`
3. `screenplay_generate@v0.1`

Each prompt contract must state its input schema, output schema, prompt/version identifier, required
evidence behavior, confidence/review behavior, model configuration, and at least one regression
fixture. Output must be JSON suitable for C's `ProviderAdapter.generate_json()` path and subsequent
Pydantic validation.

## 3. Contract rules

### Domain v0.1.2 validation

- All shared output must validate through the canonical models imported from `packages.domain`.
- Unknown fields are rejected; prompt examples must not rely on fields absent from the schema.
- `speaker_type == CHARACTER` requires a non-empty `speaker_id`.
- A screenplay `DIALOGUE` block requires a non-empty `speaker_id`.
- Evidence and reference invariants must remain valid.

### Canonical IDs

- The model must not invent or own final canonical IDs.
- B outputs semantic candidates using identifiers supplied by the application whenever available.
- Deterministic application normalization assigns final character, scene, dialogue, screenplay-block,
  rolebook, correction, and validation identifiers.
- Free-form canonical identifiers in final shared artifacts are forbidden.

### SourceSpan evidence

- Structure and screenplay outputs must reference valid application-provided `SourceSpan.id` values.
- A screenplay block without source spans is allowed only as `ADDITION` with a non-empty rationale.
- No prompt may fabricate source spans.

### Low confidence and Human Review

- Ambiguous alias or speaker decisions must retain calibrated confidence and alternatives when the
  current schema supports them.
- A low-confidence unresolved decision must create or contribute to a review item; it must not be
  silently promoted to a confirmed canonical fact.
- The application maps unresolved review items to `AgentState.pending_review_ids`; B must not define
  a second runtime review flag.

## 4. Team boundaries

### B / C Provider boundary

- B owns prompt text, prompt versions, semantic inputs/outputs, fixtures, metrics, and error analysis.
- C owns provider credentials, HTTP/API plumbing, timeout/retry policy, JSON repair, token/cost logs,
  and the `ProviderAdapter` implementation.
- B calls the C-provided abstraction and must not embed a second provider client in AI task code.

### B / A Agent boundary

- B returns typed semantic candidates and prompt metadata.
- A owns runtime state, Phase/Task routing, review gating, canonical IDs, deterministic validation,
  correction propagation, and later orchestration.
- B does not mutate `AgentState` directly or decide lifecycle transitions.

### B / D Golden Fixture boundary

- B owns the Golden Chapter and expected JSON semantics.
- D consumes those versioned fixtures for mock pages and UI tests.
- D must use C's generated OpenAPI types when the API is available; fixture changes must be announced
  and validated before D updates mocks.

## 5. First vertical-slice acceptance

The B deliverables are accepted when the fixed Golden Chapter can support this verified chain:

```text
Golden Chapter
→ deterministic SourceSpan IDs
→ Domain-valid StoryStructure with Character / Scene / Dialogue
→ at least one low-confidence review item
→ one Alias or Speaker correction
→ one CanonicalScreenplay scene with valid evidence
```

Minimum evidence for handoff:

- Golden source file and expected `structure.json` are committed together.
- Ten annotations and their guidance are reproducible.
- All three prompt contracts are versioned and include regression examples.
- Domain v0.1.2 validation passes without relaxing invariants.
- The fixture is usable by A tests, C integration, and D mocks.

## 6. New-field gate

B should not broadly expand Domain fields during this delivery. If one exact field is genuinely
P0-blocking, submit this template before changing fixtures or prompts:

```text
field:
AI task:
why P0_REQUIRED:
what behavior is blocked without it:
```

Only a concrete `P0_REQUIRED` case reviewed by A/B/C may change the shared Domain contract.
