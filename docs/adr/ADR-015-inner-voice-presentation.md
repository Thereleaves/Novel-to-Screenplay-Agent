# ADR-015: Inner Voice Presentation and Legacy Acceptance

Date: 2026-09-30. Owner: A. Related: PR #36, Issue #37.

## Status

Accepted design decision. The v0.1 acceptance clarification is applied in this branch;
the v0.2 shape below is a contract baseline, **not implemented or enabled**.
P0 remains single-chapter, linear screenplay. No production Prompt change is made.

The concrete future request/state/error/rolebook specification and owner task index are
in [the v0.2 implementation contract](../../notes/contracts/inner_voice_v0.2_implementation_contract.md).
It is a written implementation specification, not implemented runtime or generated OpenAPI.

## Context

`screenplay_generate@v0.1` explicitly places NARRATOR / INNER_VOICE in ACTION with
null speaker and permits narration/voice-over and psychological content. The B
acceptance specification nevertheless demanded visualization. The normalizer enforces
ACTION/null, line coverage and QUOTE fidelity; it does not enforce visualization.
The legacy positive fixture also contains explicit psychological text.

## Decision: v0.1 effective acceptance

1. A source-supported INNER_VOICE may remain psychological text in ACTION/null, or
   be expressed using source-supported observable detail. Neither route may invent
   thoughts, motives, actions or events, or imply that a character spoke aloud.
2. An adjacent visual anchor may provide context but does not make an unchanged
   psychological sentence a visualized action. Report fidelity and presentation separately.
3. ACTION/null is a legacy carrier, not a typed voice-over channel. A rationale saying
   "voice-over" does not establish voice identity or downstream rendering support.
4. Exactly-once means each input line_id occurs once. QUOTE on a line-linked block
   separately requires text equality after removing whitespace; punctuation is significant.
   VISUALIZE/PARAPHRASE need semantic review, not forced copying of the line text.
   No-line QUOTE validation remains the existing known limitation.
   UI/export already consume these labels, so unverified no-line QUOTE has a display
   risk. Track it as IV-Q-01; do not claim no consumers or verified verbatim fidelity.
5. The archived PR #36 block 0009 is accepted for source fidelity under this explicitly
   clarified legacy policy; visualization is NOT_COVERED. This is an A policy clarification,
   not evidence that the original visualization-only criterion passed. The scene is
   accepted with that limitation and the other recorded NOT_COVERED categories.
   No whole-chapter, upstream extraction-quality, rolebook/export or end-to-end pass follows.
   Golden candidate annotations are not promoted globally by this decision.

## Decision: v0.2 contract baseline

### Options and defaults

The versioned request/run snapshot uses one `adaptation_options` object:

```json
{"inner_voice_mode": "LEGACY", "narrator_mode": "LEGACY"}
```

- `inner_voice_mode`: LEGACY (default), VOICE_OVER, VISUALIZE.
- `narrator_mode`: LEGACY (default), VOICE_OVER, VISUALIZE.
- Missing options/fields resolve to LEGACY. LEGACY preserves the v0.1 mapping.
- Unknown values, null values or unsupported combinations are rejected before Provider.
- New presentation modes require explicit selection. No medium/genre auto-selection.
- Persist the effective options with the run and new screenplay artifact. Replays use
  the frozen run snapshot, not subsequently edited project defaults.
- Existing `target_format` remains the format input; it does not silently enable new modes.
- Narration composition is derived from actual source-supported rendered voices;
  no separate composition selector or global MIXED default is introduced in this slice.

### Data shape and mapping

New shape-bearing StoryStructure/CanonicalScreenplay/Rolebook artifacts use
`schema_version = "0.2"`; artifact revision `version` remains separate. A v0.2
CanonicalScreenplay includes effective `adaptation_options`. Legacy readers must not
parse a v0.2 artifact as v0.1 or silently drop its fields.

The v0.2 DialogueLine adds `inner_voice_owner_id: str | null = null`:

- It is permitted only on INNER_VOICE, references the current Scene cast, and represents
  an evidence-supported, reviewed attribution. Source `speaker_type` remains INNER_VOICE
  and source `speaker_id` remains null. CHARACTER and NARRATOR require owner=null.
- A source-review operation must confirm attribution before VOICE_OVER is enabled;
  the screenplay model cannot supply the trusted owner. Missing/unconfirmed attribution
  pauses before Provider, using the existing REVIEW lifecycle and a versioned review
  contract. Do not reuse REASSIGN_SPEAKER to turn an inner voice into spoken CHARACTER.
- If attribution is changed later, invalidate the affected screenplay and old/new owner
  rolebooks through the existing fixed correction mapping.

The paired `inner_voice_owner_review_status` (NOT_REQUIRED/PENDING/APPROVED) and
`inner_voice_owner_evidence_span_ids` fields, approval/reopen operations and fixed
invalidation are specified in the implementation contract. Source speaker review is
separate. Only a trusted review operation may establish APPROVED ownership.

Add `ScreenplayBlockType.VOICE_OVER` in v0.2; use existing line_id and speaker_id:

| Source | Selected mode | Block | Output speaker |
|---|---|---|---|
| CHARACTER | any | DIALOGUE | input cast speaker, unchanged |
| INNER_VOICE | LEGACY / VISUALIZE | ACTION | null |
| INNER_VOICE | VOICE_OVER | VOICE_OVER | confirmed inner_voice_owner_id |
| NARRATOR | LEGACY / VISUALIZE | ACTION | null |
| NARRATOR | VOICE_OVER | VOICE_OVER | null, displayed as third-party narrator |

- VOICE_OVER requires a known line_id; its source type determines character inner voice
  versus narrator. Narrator VOICE_OVER must never acquire a fabricated cast speaker.
- Model output speaker for inner VOICE_OVER must match the trusted owner exactly;
  linked VOICE_OVER confidence is copied from the source, not raised by generation.
- Keep DIALOGUE's nonempty cast speaker invariant and exactly-once input line coverage.
- For VISUALIZE, require observable, source-supported expression, not merely a changed
  label or adjacent action. If semantic equivalence cannot be achieved, report a semantic
  failure through the bounded validation/repair workflow; no silent deletion/fallback.
- QUOTE fidelity still applies independently to any line-linked block. A VOICE_OVER
  block may be QUOTE or a semantically reviewed rewrite; voice channel does not dictate
  the fidelity label. Do not expand the no-line QUOTE rule as part of this change.
- RolebookLineReference v0.2 requires `block_id` and `presentation` (DIALOGUE/VOICE_OVER).
  Rolebook derivation includes character-owned VOICE_OVER, retaining this voice-over marker
  and source line reference; narrator voices stay outside character rolebooks. Rolebook
  text consistency is against the canonical block, without independently regenerating it.
- Rendering/Markdown/Word distinguish VOICE_OVER from ACTION and spoken DIALOGUE,
  using source classification rather than parsing rationale/text for identity.

### Activation and owner gates

This design is not permission to emit new fields into the v0.1 endpoint or Prompt.
Activation requires coordinated, reviewed PRs:

1. A implements version dispatch, Domain/raw shape, owner-review contract, mappings,
   deterministic validators, correction impact and rolebook support.
2. B supplies paired synthetic examples and versioned Prompt/evaluation fixtures.
3. C provides OpenAPI, option persistence/run snapshot and explicit old/new readers.
4. D regenerates types and verifies UI plus Markdown/Word rendering of both versions.
5. Old-request replay, both new modes, missing attribution zero-call pause, narrator
   impersonation rejection, line coverage/fidelity, rolebook coverage and export checks
   pass before the new mode is enabled. Provider use remains separately bounded.

## Deferred profile work

Media/genre/audience/duration axes and layered composition are accepted as research
direction, not production enums or defaults. B first supplies a limited evidence matrix
and paired examples; quantitative or universal claims need directly inspectable sources.
Future resolution order is explicit user option > published profile result > LEGACY;
the profile resolver must define conflict handling before activation.
Interactive branches, murder-game multi-view scripts, AI storyboards and video prompts
remain separate roadmap work. Full profile coverage does not block current acceptance.

## Consequences

A has made the scope/default/representation decisions; B can independently prepare
examples and research now. Implementation of new modes remains version-gated. Issue #37
may close as a design decision once this record is published and follow-up tasks are
tracked; neither the external issue nor PR #36 is closed/merged by this local change.

Repository task IDs IV-A-01/02, IV-B-01, IV-C-01, IV-D-01 and IV-Q-01 track implementation,
research and label display risk without implying external GitHub issues already exist.
