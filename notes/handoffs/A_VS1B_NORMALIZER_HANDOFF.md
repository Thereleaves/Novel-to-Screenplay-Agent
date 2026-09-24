# A Handoff — VS1B raw normalization and review gate

> Owner: A · 2026-09-24 · Base: PR #27 `B@e7ecef3`
>
> Status: `CONTRACT_IMPLEMENTED / FAKE_FIRST_INTEGRATION_PENDING`

This branch closes A's offline normalization portion of
`A_VS1B_CONTRACT_REVIEW_GATE.md` §§2, 4–5. It adds no Provider call, no
Domain/OpenAPI/storage change, and no real `adapt_scene` run.

## Boundary

- `prepare_adapt_scene()` derives a scene's canonical cast, dialogue and spans.
  Existing pending review IDs or a PENDING scene line yield `NOT_RUN`, `REVIEW`,
  `WAITING_REVIEW`, and **no Provider messages**. A ready scene produces only
  B's deterministic message pair and records Prompt version `v0.1`.
- `RawBlock` and `RawScreenplayScene` strictly accept the frozen raw shape and
  reject extra fields, including model-supplied canonical IDs.
- `normalize_screenplay_scene()` assigns deterministic scene/block IDs; checks
  exact source Scene, first heading, strict block/transformation values,
  exactly-once line coverage, character/narrator block type and speaker,
  DIALOGUE confidence, cast, and evidence boundaries; strips raw `reasoning`.
  The result must pass A3 reference and evidence validation before return.

## Verification

- 26 focused synthetic tests cover the ready path, pause with zero dispatch,
  raw shape, input immutability, malformed output, and A3 validation.
- Full Python gate: 338 passed; Ruff, compileall, pip check and diff check pass.
- Provider physical calls: 0. No API key or source/raw response was printed.

## Next gate

Merge/rebase after PR #27. Then implement **one bounded fake-first VS1B
integration in a separate PR** using this plan and normalizer. A real Provider
diagnostic remains separately authorized and is not part of this branch.
