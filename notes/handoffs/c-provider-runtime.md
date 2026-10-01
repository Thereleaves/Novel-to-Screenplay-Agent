# C Provider / Runtime Stability Handoff

> Branch: `codex/c-provider-runtime`
>
> Baseline: `origin/main@8001ad4ab1eb6b8093da355afe8feeeec496be8f`
>
> Provider calls: `0` (all verification used local fakes)

## Scope

This work is limited to the OpenAI-compatible adapter and its tests. It does not change Prompt assets,
Domain or Raw schemas, normalization, Golden data, VS1A orchestration, API routes, or storage schemas.

## Implemented behavior

- Every completion request now has a positive output cap. The default is `8192` tokens and callers may
  select a different cap through the backward-compatible `DeepSeekProvider` constructor.
- `finish_reason=length` is a terminal `LLMOutputTruncatedError`. Truncated JSON is not sent through the
  validation-repair path and does not create a second Provider call.
- `thinking` and `reasoning` controls are mutually exclusive and pass through in the compatible request
  body only when explicitly configured.
- `generate_json()` requests `response_format={"type": "json_object"}` by default. `generate_text()` does
  not set a response format.
- Streaming and non-streaming use the same content, usage, finish-reason, request-ID, latency, cost, and
  truncation handling. Streaming requests ask the compatible endpoint to include usage in the final
  chunk.
- In-memory `LLMCallRecord` now carries the opaque request ID and finish reason in addition to existing
  model, stage, Prompt version, usage, latency, and cost fields.
- Provider failure records store only the exception class name, never the exception message. The final
  structured-output failure also raises a fixed-message exception without chaining the validation error,
  because validation details may embed model output.
- Repair calls are marked with `repaired=True` in their own call record.

## Safety properties

The adapter does not add messages, source text, Prompt/schema text, Authorization data, API keys, raw
responses, model content, or exception messages to call records. Synthetic regression tests include
secret-like strings and verify that the public record representation excludes them.

The caller still receives the original SDK exception so normal error handling remains possible; callers
must continue to report only its type at user-facing boundaries.

## Contract impact

- `LLMProvider.generate_text()` and `LLMProvider.generate_json()` signatures are unchanged.
- Domain, OpenAPI, Prompt input/output, Raw schema, and storage schema are unchanged.
- `DeepSeekProvider.__init__` has additive optional controls: `max_output_tokens`, `stream`, `thinking`,
  `reasoning`, and `json_response_format`. Existing construction remains valid.
- Two typed adapter errors are additive exports: `LLMOutputTruncatedError` and
  `LLMStructuredOutputError`. Both retain compatibility with existing generic exception handling.
- New request-ID and finish-reason fields are currently in-memory only. Persisting them would require a
  separately reviewed storage migration; this branch deliberately does not alter existing databases.

No breaking shared-contract change was required. A should nevertheless review the additive constructor
controls and exception exports as part of the normal Provider public-interface audit before merge.

## Offline verification

- Provider unit tests: `20 passed`.
- Full suite: `252 passed` (one dependency deprecation warning from Starlette/AnyIO).
- Ruff: passed.
- `compileall`: passed.
- `pip check`: passed.
- `git diff --check`: passed.

No real Provider smoke was run and no credential was read.

## Remaining integration note

Existing runtime callers receive the safe default output cap and JSON response format without changes.
Streaming and thinking/reasoning remain explicit constructor choices. If a product entrypoint needs them
selected from environment settings, that wiring should be reviewed alongside the entrypoint owner rather
than added to VS1A orchestration opportunistically in this branch.
