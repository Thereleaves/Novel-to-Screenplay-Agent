# A Handoff — VS1B bounded fake-first scene integration

> Owner: A · 2026-09-24 · Base: PR #29 `ce39f1f` (itself based on PR #27)
>
> Status: `FAKE_FIRST_PASS / REAL_PROVIDER_NOT_RUN`

`run_vs1b_one_scene()` joins the completed review gate, B's
`screenplay_generate@v0.1` asset, C's `LLMProvider.generate_json()` protocol,
and A's strict normalization for **one named Scene**. It has no CLI, full-book
loop, persistence or real-Provider diagnostic.

## Observed fake-first behavior

- Unresolved review returns `NOT_RUN`, `REVIEW / WAITING_REVIEW`, no messages
  dispatched and zero fake Provider calls.
- A ready scene makes exactly one **logical** `ADAPT_SCENE` call with the
  `quality` tier, `screenplay_generate@v0.1`, and `RawScreenplayScene` response
  model. The normalized `ScreenplayScene` is returned in memory; no completed
  `CanonicalScreenplay` or persisted artifact is implied.
- Context, Provider, Raw validation and normalization failures have distinct
  safe error codes. Error messages expose code, scene ID, logical call count
  and cause type; no source text or raw response is included.
- The fake Provider test records protocol calls only. Physical request count,
  repair attempts, latency, tokens and semantic quality remain unobserved.

## Verification

- 8 focused integration tests; full Python suite **346 passed**.
- Ruff, compileall, pip check, and `git diff --check` passed.
- Real Provider calls: **0**. Domain, Prompt, OpenAPI and storage contracts
  unchanged.

## Dependency and next gate

Review/merge order: PR #27 → PR #29 → this integration PR. After all three
land, any real Provider diagnostic needs its own explicit, bounded run plan,
credential gate and quota controls. Do not treat fake-first results as real
model quality evidence.
