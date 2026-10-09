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
from packages.agent.review import DialogueReviewAcceptance, accept_dialogue_review
from packages.agent.screenplay_normalization import (
    AdaptScenePlan,
    RawBlock,
    RawScreenplayScene,
    normalize_screenplay_scene,
    prepare_adapt_scene,
)
from packages.agent.single_scene_execution import (
    SingleSceneCandidate,
    SingleSceneExecutionResult,
    SingleSceneInputError,
    execute_single_scene,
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
from packages.agent.vs1b import VS1BExecutionError, VS1BResult, run_vs1b_one_scene

__all__ = [
    "AdaptScenePlan",
    "AgentError",
    "AgentState",
    "DialogueNormalizationResult",
    "DialogueReviewAcceptance",
    "RawBlock",
    "RawCharacter",
    "RawScene",
    "RawScreenplayScene",
    "RawStoryStructure",
    "RawUnresolved",
    "RunLifecycleStatus",
    "RunStatus",
    "SingleSceneCandidate",
    "SingleSceneExecutionResult",
    "SingleSceneInputError",
    "StructureCoreNormalizationResult",
    "VS1ACallTrace",
    "VS1AExecutionError",
    "VS1AMode",
    "VS1AResult",
    "VS1BExecutionError",
    "VS1BResult",
    "accept_dialogue_review",
    "apply_correction",
    "assemble_story_structure",
    "derive_rolebook",
    "execute_single_scene",
    "get_affected_artifacts",
    "needs_review",
    "next_phase",
    "normalize_dialogue_set",
    "normalize_screenplay_scene",
    "normalize_structure_core",
    "prepare_adapt_scene",
    "record_correction_resolution",
    "run_vs1a",
    "run_vs1b_one_scene",
    "to_run_status",
    "validate_evidence_integrity",
    "validate_references",
    "validate_rolebook_consistency",
]
