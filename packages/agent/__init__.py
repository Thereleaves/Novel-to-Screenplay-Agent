"""Stable public imports for the P0 Agent Runtime Contract v0.1."""

from packages.agent.corrections import (
    apply_correction,
    get_affected_artifacts,
    record_correction_resolution,
)
from packages.agent.dialogue_normalization import (
    DialogueNormalizationResult,
    assemble_story_structure,
    normalize_dialogue_set,
)
from packages.agent.state import AgentError, AgentState, RunLifecycleStatus, RunStatus
from packages.agent.structure_normalization import (
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RawUnresolved,
    StructureCoreNormalizationResult,
    normalize_structure_core,
)
from packages.agent.transitions import needs_review, next_phase, to_run_status
from packages.agent.validation import (
    derive_rolebook,
    validate_evidence_integrity,
    validate_references,
    validate_rolebook_consistency,
)
from packages.agent.vs1a import (
    VS1ACallTrace,
    VS1AExecutionError,
    VS1AMode,
    VS1AResult,
    run_vs1a,
)

__all__ = [
    "AgentError",
    "AgentState",
    "DialogueNormalizationResult",
    "RawCharacter",
    "RawScene",
    "RawStoryStructure",
    "RawUnresolved",
    "RunLifecycleStatus",
    "RunStatus",
    "StructureCoreNormalizationResult",
    "VS1ACallTrace",
    "VS1AExecutionError",
    "VS1AMode",
    "VS1AResult",
    "apply_correction",
    "assemble_story_structure",
    "derive_rolebook",
    "get_affected_artifacts",
    "needs_review",
    "next_phase",
    "normalize_dialogue_set",
    "normalize_structure_core",
    "record_correction_resolution",
    "run_vs1a",
    "to_run_status",
    "validate_evidence_integrity",
    "validate_references",
    "validate_rolebook_consistency",
]
