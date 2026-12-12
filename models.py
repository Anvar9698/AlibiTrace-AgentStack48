"""Typed data contracts for AlibiTrace evidence and review workflows."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


PersonStatus = Literal["Witness", "Person of Interest", "Key Suspect", "Cleared"]
ReviewStatus = Literal["Pending Review", "Verified Finding", "Dismissed"]


class AlibiTraceModel(BaseModel):
    """Base model with strict, consistent validation for application records."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class EvidenceItem(AlibiTraceModel):
    """A source document with immutable identifying and provenance metadata."""

    source_id: str = Field(min_length=1)
    source_type: str = Field(min_length=1)
    filename: str = Field(min_length=1)
    uploaded_at: datetime
    uploaded_by: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-fA-F0-9]{64}$")
    content: str

    @field_validator("sha256")
    @classmethod
    def normalize_sha256(cls: type[EvidenceItem], value: str) -> str:
        """Store hexadecimal digests in a consistent lowercase form."""
        return value.lower()


class EvidenceConfidence(AlibiTraceModel):
    """Explainable verification signals; these are not probability scores."""

    citation_verified: bool = False
    timeline_verified: bool = False
    human_reviewed: bool = False
    confidence_reason: str = "Requires source and investigator review."


class TimelineEvent(AlibiTraceModel):
    """The four fields extracted from a source for deterministic time auditing."""

    actor: str = "Unknown"
    time: str = "Unknown"
    location: str = "Unknown"
    source_id: str = "Unknown"


class Contradiction(AlibiTraceModel):
    """A reviewable pair of source-grounded claims, never a final conclusion."""

    contradiction_id: str = Field(default_factory=lambda: uuid4().hex)
    claim_quote: str = Field(min_length=1)
    contradicting_fact: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    contradicting_source_id: str = Field(min_length=1)
    verification_status: str = "Unverified Citation — Check Source"
    review_status: ReviewStatus = "Pending Review"
    explanation: str = ""
    confidence: EvidenceConfidence = Field(default_factory=EvidenceConfidence)
    sources_used: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


class EntityMention(AlibiTraceModel):
    """A name or place extracted from a source, with its source identifier."""

    name: str = Field(min_length=1)
    entity_type: Literal["Person", "Location", "Organization", "Evidence", "Other"]
    source_id: str = Field(min_length=1)


class StatementChange(AlibiTraceModel):
    """A reported variation between statements, pending human interpretation."""

    person_name: str = Field(min_length=1)
    earlier_statement: str = Field(min_length=1)
    later_statement: str = Field(min_length=1)
    source_ids: list[str] = Field(min_length=1)
    uncertainties: list[str] = Field(default_factory=list)


class SuspectDossier(AlibiTraceModel):
    """A person-centered summary that keeps status under investigator control."""

    suspect_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    status: PersonStatus = "Person of Interest"
    known_statements: list[str] = Field(default_factory=list)
    statement_changes: list[str] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    recommended_follow_up_questions: list[str] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)


class CaseAnalysisUpdate(AlibiTraceModel):
    """Structured response returned by the AI analysis engine."""

    case_id: str = Field(min_length=1)
    entities: list[EntityMention] = Field(default_factory=list)
    timeline_events: list[TimelineEvent] = Field(default_factory=list)
    suspect_dossiers: list[SuspectDossier] = Field(default_factory=list)
    statement_changes: list[StatementChange] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)
    sources_used: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    missing_information_and_uncertainties: list[str] = Field(default_factory=list)


class CaseOverview(AlibiTraceModel):
    """A compact, source-aware view of the current investigation."""

    case_id: str
    title: str
    evidence: list[EvidenceItem] = Field(default_factory=list)
    analysis: CaseAnalysisUpdate | None = None


class RelationshipEdge(AlibiTraceModel):
    """A weighted, explainable link between people, sources, places, or events."""

    source: str = Field(min_length=1)
    target: str = Field(min_length=1)
    relationship: str = Field(min_length=1)
    weight: float = Field(default=1.0, gt=0)
    source_ids: list[str] = Field(default_factory=list)


class TimelineConflict(AlibiTraceModel):
    """A deterministic overlap finding between source-referenced events."""

    actor: str
    event_ids: list[str] = Field(min_length=2)
    locations: list[str] = Field(min_length=2)
    source_ids: list[str] = Field(min_length=2)
    reason: str


class TimelineAuditResult(AlibiTraceModel):
    """The result and limitations of a deterministic timeline audit."""

    passed: bool
    conflicts: list[TimelineConflict] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    events_examined: int = Field(ge=0)
    backend: str = "local-subprocess"
    sandbox_api_key_configured: bool = False
