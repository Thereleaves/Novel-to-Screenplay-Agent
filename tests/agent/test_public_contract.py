from typing import get_args

from packages.agent import (
    AgentError,
    AgentState,
    DialogueNormalizationResult,
    RawCharacter,
    RawScene,
    RawStoryStructure,
    RawUnresolved,
    RunLifecycleStatus,
    RunStatus,
    StructureCoreNormalizationResult,
    VS1AS0Result,
    apply_correction,
    assemble_story_structure,
    get_affected_artifacts,
    needs_review,
    next_phase,
    normalize_dialogue_set,
    normalize_structure_core,
    record_correction_resolution,
    run_vs1a_s0,
    to_run_status,
)
from packages.domain import Phase, Task, ValidationIssue


def test_stable_public_imports() -> None:
    assert AgentState.__name__ == "AgentState"
    assert AgentError.__name__ == "AgentError"
    assert RunStatus.__name__ == "RunStatus"
    assert RunLifecycleStatus.__name__ == "RunLifecycleStatus"
    assert DialogueNormalizationResult.__name__ == "DialogueNormalizationResult"
    assert RawCharacter.__name__ == "RawCharacter"
    assert RawScene.__name__ == "RawScene"
    assert RawStoryStructure.__name__ == "RawStoryStructure"
    assert RawUnresolved.__name__ == "RawUnresolved"
    assert StructureCoreNormalizationResult.__name__ == "StructureCoreNormalizationResult"
    assert VS1AS0Result.__name__ == "VS1AS0Result"
    assert callable(apply_correction)
    assert callable(assemble_story_structure)
    assert callable(get_affected_artifacts)
    assert callable(needs_review)
    assert callable(next_phase)
    assert callable(normalize_dialogue_set)
    assert callable(normalize_structure_core)
    assert callable(record_correction_resolution)
    assert callable(run_vs1a_s0)
    assert callable(to_run_status)


def test_runtime_contract_does_not_duplicate_domain_types() -> None:
    assert AgentState.model_fields["phase"].annotation is Phase
    assert Task in get_args(AgentState.model_fields["task"].annotation)
    assert ValidationIssue in get_args(AgentState.model_fields["validation_issues"].annotation)
    assert AgentError.model_fields["phase"].annotation is Phase
    assert RunStatus.model_fields["phase"].annotation is Phase
