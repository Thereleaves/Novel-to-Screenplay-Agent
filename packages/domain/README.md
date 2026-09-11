# Domain Schema v0.1.3

Import the shared contract from `packages.domain`. Models reject unknown fields and emit
JSON-compatible enum values with `model_dump(mode="json")`.

`Task.EXTRACT_STRUCTURE` is the additive v0.1.3 task extension for one monolithic P0
structure-extraction call. Artifact JSON models keep `schema_version = "0.1"`.

Valid source span:

```json
{
  "id": "src:demo:0:0",
  "document_id": "demo",
  "chapter_index": 0,
  "paragraph_index": 0,
  "original_text": "夜雨落在窗上。",
  "normalized_text": "夜雨落在窗上。"
}
```

An invented screenplay block has no source span, so it must declare `ADDITION` and give
a rationale:

```json
{
  "id": "block:1",
  "scene_id": "screenplay-scene:1",
  "block_type": "ACTION",
  "text": "墙上的钟停在午夜。",
  "source_span_ids": [],
  "transformation_type": "ADDITION",
  "rationale": "Adds a shootable visual cue without changing the plot."
}
```

A `ScreenplayBlock` with `block_type = "DIALOGUE"` must provide a non-empty `speaker_id`.
Other block types do not gain this restriction.

`CanonicalScreenplay` is the only source of truth for screenplay dialogue. A rolebook's
deterministic core stores canonical `line_id` references and matching text; it must never
ask an LLM to regenerate that text. Cross-artifact 100% line coverage is enforced by the
later deterministic validator, not by this standalone schema.

Canonical IDs are assigned by deterministic application code, never freely by an LLM. Use
the helpers exported from `packages.domain` for Character, Scene, DialogueLine,
ScreenplayBlock, Rolebook, and CorrectionRule IDs. Raw semantic output must be normalized and
assigned IDs before validation as a canonical model.

`CorrectionRule` is a discriminated union. Validate standalone data with
`TypeAdapter(CorrectionRule)`; FastAPI can use the exported annotation directly as a request
body type. `ALIAS_REMAP` and `REASSIGN_SPEAKER` each expose a distinct typed payload.

`StoryStructure`, `CanonicalScreenplay`, `Rolebook`, and `ValidationReport` declare
`schema_version = "0.1"`. This describes the JSON structure and is separate from an artifact
revision field such as `version`.
