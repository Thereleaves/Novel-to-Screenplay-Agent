# Domain Schema v0.1

Import the shared contract from `packages.domain`. Models reject unknown fields and emit
JSON-compatible enum values with `model_dump(mode="json")`.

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

`CanonicalScreenplay` is the only source of truth for screenplay dialogue. A rolebook's
deterministic core stores canonical `line_id` references and matching text; it must never
ask an LLM to regenerate that text. Cross-artifact 100% line coverage is enforced by the
later deterministic validator, not by this standalone schema.
