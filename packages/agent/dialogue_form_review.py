"""Explicit source-bound reclassification as non-spoken reference, not deletion."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from packages.agent.scene_metadata_review import MetadataCitation


class DialogueFormDecision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    review_id: str = Field(min_length=1)
    decision_id: str = Field(min_length=1)
    expected_line_sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    target_form: Literal['NON_SPOKEN_REFERENCE']
    reviewer: Literal['AGENT', 'HUMAN']
    reason: str = Field(min_length=8, max_length=2000)
    citations: list[MetadataCitation] = Field(min_length=1, max_length=200)
