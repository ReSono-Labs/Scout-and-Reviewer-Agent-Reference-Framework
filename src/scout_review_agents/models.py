from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class DecisionLogEntry(BaseModel):
    step: str = Field(min_length=1, max_length=120)
    action: str = Field(min_length=1, max_length=220)
    reason: str = Field(min_length=1, max_length=700)
    result: str | None = Field(default=None, max_length=700)


class Candidate(BaseModel):
    label: str = Field(min_length=1, max_length=220)
    url: str | None = Field(default=None, max_length=1200)
    kind: str = Field(min_length=1, max_length=120)
    claimed_relevance: str = Field(min_length=1, max_length=900)
    evidence: str = Field(min_length=1, max_length=1200)
    artifact_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
    needs_review: bool = True


class SkippedItem(BaseModel):
    url: str | None = Field(default=None, max_length=1200)
    reason: str = Field(min_length=1, max_length=900)
    source: str | None = Field(default=None, max_length=240)


class ScoutOutput(BaseModel):
    target_key: str = Field(min_length=1, max_length=120)
    run_status: Literal["completed", "partial", "tool_failure"]
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1, max_length=1600)
    decision_log: list[DecisionLogEntry] = Field(default_factory=list)
    possible_candidates: list[Candidate] = Field(default_factory=list)
    rejected_or_skipped: list[SkippedItem] = Field(default_factory=list)
    tool_observations: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)


class CandidateAssessment(BaseModel):
    label: str = Field(min_length=1, max_length=240)
    url: str | None = Field(default=None, max_length=1200)
    claimed_kind: str = Field(min_length=1, max_length=140)
    decision: Literal["accept_for_human_review", "needs_more_evidence", "reject"]
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_strength: str = Field(min_length=1, max_length=140)
    official_boundary_assessment: str = Field(min_length=1, max_length=700)
    target_fit_assessment: str = Field(min_length=1, max_length=800)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    missing_evidence: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)


class ScoutEfficiencyAssessment(BaseModel):
    rating: str = Field(min_length=1, max_length=100)
    useful_tool_calls: list[int] = Field(default_factory=list)
    low_value_tool_calls: list[int] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)


class ReviewOutput(BaseModel):
    target_key: str = Field(min_length=1, max_length=120)
    review_status: Literal["pass", "retry", "needs_human_review", "fail"]
    recommended_action: Literal[
        "pass_to_human_review",
        "needs_confirmation",
        "retry_with_specific_instruction",
        "reject_candidate",
        "insufficient_evidence",
    ]
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str = Field(min_length=1, max_length=1600)
    candidate_assessments: list[CandidateAssessment] = Field(default_factory=list)
    evidence_gaps: list[str] = Field(default_factory=list)
    required_human_checks: list[str] = Field(default_factory=list)
    confirmation_questions: list[str] = Field(default_factory=list)
    retry_instruction: str | None = Field(default=None, max_length=1400)
    scout_efficiency: ScoutEfficiencyAssessment
    promotion_allowed: Literal[False] = False
