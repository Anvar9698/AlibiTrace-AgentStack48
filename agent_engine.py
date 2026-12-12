"""Gemini-backed structured analysis with source and uncertainty validation."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Sequence

from pydantic import BaseModel, ValidationError

from google import genai
from google.genai import errors, types

from models import (
    CaseAnalysisUpdate,
    Contradiction,
    EvidenceItem,
    StatementChange,
    SuspectDossier,
    TimelineEvent,
)

MODEL_NAME = "gemini-2.5-flash"


def build_gemini_response_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Build a Gemini-compatible JSON Schema from a Pydantic response model.

    Pydantic's schema contains fields such as ``additionalProperties``,
    ``$defs``, and ``$ref`` that are not accepted by Gemini 2.5 Flash's
    ``response_schema`` representation. Expand local references and retain
    only the JSON Schema subset used by this response model.
    """
    source_schema = model.model_json_schema()
    definitions = source_schema.get("$defs", {})
    supported_fields = ("type", "properties", "required", "items", "enum")

    def expand(node: dict[str, Any], active_refs: frozenset[str]) -> dict[str, Any]:
        """Expand local model references and strip unsupported schema keywords."""
        reference = node.get("$ref")
        if reference:
            if not reference.startswith("#/$defs/"):
                raise ValueError(f"Unsupported non-local JSON Schema reference: {reference}")
            if reference in active_refs:
                raise ValueError(f"Recursive model schemas are not supported: {reference}")
            definition_name = reference.removeprefix("#/$defs/")
            definition = definitions.get(definition_name)
            if not isinstance(definition, dict):
                raise ValueError(f"Unresolved Pydantic JSON Schema reference: {reference}")
            return expand(definition, active_refs | {reference})

        schema: dict[str, Any] = {}
        for field_name in supported_fields:
            value = node.get(field_name)
            if field_name == "properties" and isinstance(value, dict):
                schema[field_name] = {
                    property_name: expand(property_schema, active_refs)
                    for property_name, property_schema in value.items()
                }
            elif field_name == "items" and isinstance(value, dict):
                schema[field_name] = expand(value, active_refs)
            elif field_name == "required" and isinstance(value, list):
                schema[field_name] = list(value)
            elif field_name == "enum" and isinstance(value, list):
                schema[field_name] = list(value)
            elif field_name == "type" and isinstance(value, str):
                schema[field_name] = value

        properties = schema.get("properties")
        if isinstance(properties, dict):
            # Gemini structured output expects every declared property to be
            # emitted; Pydantic supplies defaults for optional model fields.
            schema["required"] = list(properties)
        return schema

    result = expand(source_schema, frozenset())
    if result.get("type") != "object" or not result.get("properties"):
        raise ValueError(f"{model.__name__} must define an object response schema.")
    return result


def _decode_json_response(text: str) -> dict[str, Any]:
    """Decode a JSON object from plain or fenced model output."""
    candidate = text.strip()
    fenced_match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", candidate, re.IGNORECASE | re.DOTALL)
    if fenced_match:
        candidate = fenced_match.group(1).strip()
    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        payload = None
        for index, character in enumerate(candidate):
            if character != "{":
                continue
            try:
                payload, _ = decoder.raw_decode(candidate[index:])
                break
            except json.JSONDecodeError:
                continue
    if not isinstance(payload, dict):
        raise ValueError("Gemini response did not contain a JSON object.")
    return payload


def _parse_analysis_response(response: Any) -> CaseAnalysisUpdate:
    """Validate parsed SDK output, falling back to JSON text when needed."""
    parsed_error: Exception | None = None
    parsed = getattr(response, "parsed", None)
    if parsed is not None:
        try:
            if isinstance(parsed, str):
                return CaseAnalysisUpdate.model_validate(_decode_json_response(parsed))
            return CaseAnalysisUpdate.model_validate(parsed)
        except (ValidationError, TypeError, ValueError) as error:
            parsed_error = error

    response_text = getattr(response, "text", None)
    if isinstance(response_text, str) and response_text.strip():
        try:
            return CaseAnalysisUpdate.model_validate(_decode_json_response(response_text))
        except (ValidationError, TypeError, ValueError) as error:
            raise AIAnalysisError(
                "Gemini output failed Pydantic validation in both parsed and text forms."
            ) from error

    raise AIAnalysisError("Gemini returned no valid structured analysis.") from parsed_error


class AIConfigurationError(RuntimeError):
    """Raised when structured analysis is requested without a Gemini key."""


class AIAnalysisError(RuntimeError):
    """Raised when Gemini cannot provide a valid structured analysis."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        """Store an optional upstream status for targeted recovery."""
        super().__init__(message)
        self.status_code = status_code


def normalize_quote(text: str) -> str:
    """Normalize whitespace and punctuation for deterministic quote matching."""
    import unicodedata

    normalized_chars = []
    for character in unicodedata.normalize("NFKC", text).casefold():
        if unicodedata.category(character).startswith("P"):
            normalized_chars.append(" ")
        else:
            normalized_chars.append(character)
    return " ".join("".join(normalized_chars).split())


def validate_verbatim_quote(quote: str, source_text: str) -> bool:
    """Return whether a quote appears in its source after safe normalization."""
    normalized_quote = normalize_quote(quote)
    normalized_source = normalize_quote(source_text)
    return bool(normalized_quote) and normalized_quote in normalized_source


def validate_contradiction_citations(
    contradiction: Contradiction,
    evidence_by_id: dict[str, EvidenceItem],
) -> Contradiction:
    """Verify both quoted sides and keep every unverified finding clearly marked."""
    claim_source = evidence_by_id.get(contradiction.source_id)
    fact_source = evidence_by_id.get(contradiction.contradicting_source_id)
    citation_verified = bool(
        claim_source
        and fact_source
        and validate_verbatim_quote(contradiction.claim_quote, claim_source.content)
        and validate_verbatim_quote(contradiction.contradicting_fact, fact_source.content)
    )
    uncertainties = list(contradiction.uncertainties)
    confidence_reason = "Both quotations were found in their cited source documents."
    verification_status = "Verified Citation"
    if not citation_verified:
        verification_status = "Unverified Citation — Check Source"
        confidence_reason = "At least one quotation or source identifier did not match the stored evidence."
        uncertainties.append("Citation could not be verified against both cited source documents.")
    return contradiction.model_copy(
        update={
            "verification_status": verification_status,
            "confidence": contradiction.confidence.model_copy(
                update={
                    "citation_verified": citation_verified,
                    "human_reviewed": False,
                    "confidence_reason": confidence_reason,
                }
            ),
            "review_status": "Pending Review",
            "sources_used": [
                source_id
                for source_id in (contradiction.source_id, contradiction.contradicting_source_id)
                if source_id in evidence_by_id
            ],
            "uncertainties": list(dict.fromkeys(uncertainties)),
        }
    )


def _sanitize_source_ids(analysis: CaseAnalysisUpdate, evidence_ids: set[str]) -> CaseAnalysisUpdate:
    """Replace unknown source references with Unknown and record that limitation."""
    uncertainties = list(analysis.uncertainties)

    def valid_or_unknown(source_id: str) -> str:
        """Retain known evidence IDs and explicitly record invalid references."""
        if source_id in evidence_ids:
            return source_id
        uncertainties.append(f"Unrecognized source identifier {source_id!r} was not used.")
        return "Unknown"

    events: list[TimelineEvent] = []
    for event in analysis.timeline_events:
        source_id = valid_or_unknown(event.source_id)
        events.append(event.model_copy(update={"source_id": source_id}))

    dossiers: list[SuspectDossier] = []
    for dossier in analysis.suspect_dossiers:
        valid_sources = [valid_or_unknown(source_id) for source_id in dossier.sources_used]
        dossier_timeline = [
            event for event in analysis.timeline_events if event.actor.casefold() == dossier.name.casefold()
        ]
        dossiers.append(
            dossier.model_copy(
                update={
                    "sources_used": [source_id for source_id in valid_sources if source_id != "Unknown"],
                    "timeline": dossier_timeline,
                }
            )
        )

    changes: list[StatementChange] = []
    for change in analysis.statement_changes:
        valid_sources = [valid_or_unknown(source_id) for source_id in change.source_ids]
        changes.append(
            change.model_copy(
                update={"source_ids": [source_id for source_id in valid_sources if source_id != "Unknown"]}
            )
        )

    entities = []
    for entity in analysis.entities:
        entities.append(entity.model_copy(update={"source_id": valid_or_unknown(entity.source_id)}))

    valid_top_level_sources = [valid_or_unknown(source_id) for source_id in analysis.sources_used]
    return analysis.model_copy(
        update={
            "timeline_events": events,
            "suspect_dossiers": dossiers,
            "statement_changes": changes,
            "entities": entities,
            "sources_used": [source_id for source_id in valid_top_level_sources if source_id != "Unknown"],
            "uncertainties": list(dict.fromkeys(uncertainties)),
        }
    )


def analyze_evidence(
    case_id: str,
    evidence: Sequence[EvidenceItem],
    api_key: str | None = None,
) -> CaseAnalysisUpdate:
    """Ask Gemini for source-grounded structured analysis, then validate citations."""
    if not evidence:
        raise ValueError("Add at least one evidence document before running an investigation.")
    key = api_key or os.getenv("GEMINI_API_KEY")
    if not key:
        raise AIConfigurationError("Set GEMINI_API_KEY to run AI analysis.")

    evidence_payload = [
        {
            "source_id": item.source_id,
            "source_type": item.source_type,
            "filename": item.filename,
            "content": item.content,
        }
        for item in evidence
    ]
    prompt = f"""Analyze the provided evidence for case {case_id}. Return only the requested
CaseAnalysisUpdate structured schema. Every finding must be grounded in the supplied source IDs.

Rules:
- Do not decide or imply a person's guilt, innocence, or legal outcome.
- Use only the allowed person statuses in the schema.
- Set every dossier status to Person of Interest; only an investigator may change it.
- For each contradiction, quote the claim and contradicting fact verbatim and use their actual source IDs.
- Set every contradiction review_status to Pending Review. Do not mark any finding human-reviewed.
- For timeline_events, extract only actor, time, location, and source_id; use Unknown when absent.
- Copy time expressions as stated. Never calculate durations, overlaps, chronology conflicts, or time conversions.
- Do not infer missing facts. Include missing information and uncertainty explicitly.
- Follow-up questions must be neutral and non-leading.
- Include sources_used and uncertainties at the top level and on each suspect dossier.
- Make clear that statement variations and conflicts require investigator review.

Evidence:
{evidence_payload}"""

    client = genai.Client(api_key=key)
    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=build_gemini_response_schema(CaseAnalysisUpdate),
                temperature=0,
            ),
        )
    except errors.APIError as error:
        if error.code == 503 or error.status in (503, "503", "UNAVAILABLE"):
            raise AIAnalysisError(
                "Gemini is temporarily unavailable due to model capacity limits.",
                status_code=503,
            ) from error
        raise AIAnalysisError(f"Gemini analysis request failed: {error}") from error
    except (OSError, TimeoutError) as error:
        raise AIAnalysisError(f"Gemini analysis request failed: {error}") from error
    finally:
        client.close()

    analysis = _parse_analysis_response(response)

    if analysis.case_id != case_id:
        analysis = analysis.model_copy(update={"case_id": case_id})
    valid_ids = {item.source_id for item in evidence}
    analysis = _sanitize_source_ids(analysis, valid_ids)
    evidence_by_id = {item.source_id: item for item in evidence}
    verified_contradictions = [
        validate_contradiction_citations(item, evidence_by_id) for item in analysis.contradictions
    ]
    return analysis.model_copy(update={"contradictions": verified_contradictions})
