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
from packages.agent.vs1a_s0 import VS1AS0Result, run_vs1a_s0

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
    "VS1AS0Result",
    "apply_correction",
    "assemble_story_structure",
    "get_affected_artifacts",
    "needs_review",
    "next_phase",
    "normalize_dialogue_set",
    "normalize_structure_core",
    "record_correction_resolution",
    "run_vs1a_s0",
    "to_run_status",
]
