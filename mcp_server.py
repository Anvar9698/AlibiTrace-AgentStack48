"""FastAPI discovery manifest and FastMCP investigation toolkit."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import networkx as nx
from fastapi import FastAPI, HTTPException
from fastmcp import FastMCP

from models import (
    CaseAnalysisUpdate,
    CaseOverview,
    EvidenceItem,
    RelationshipEdge,
)
from sandbox_runner import verify_timeline_in_sandbox as run_timeline_audit


ROOT = Path(__file__).parent
SAMPLE_PATH = ROOT / "sample_case.json"
MANIFEST_PATH = ROOT / ".well-known" / "agent.json"
app = FastAPI(
    title="AlibiTrace Discovery API",
    description="Well-known agent discovery manifest for the AlibiTrace human-reviewed MCP toolkit.",
    version="1.0.0",
)
mcp = FastMCP(
    "AlibiTrace Forensic Investigation Toolkit",
    instructions=(
        "Organize source documents and deterministic timeline audits. "
        "Contradictions remain Pending Review until an investigator acts. "
        "Never make a final judgment about a person."
    ),
)
CASE_STORE: dict[str, dict[str, Any]] = {}


def _initialize_case_store() -> None:
    """Load the included demonstration case into this MCP server process."""
    try:
        sample = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
        evidence = [EvidenceItem.model_validate(item) for item in sample["evidence"]]
        analysis = CaseAnalysisUpdate.model_validate(sample["analysis"])
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
        raise RuntimeError(f"Unable to initialize the demo case for MCP tools: {error}") from error
    CASE_STORE[sample["case_id"]] = {
        "overview": CaseOverview(
            case_id=sample["case_id"],
            title=sample["title"],
            evidence=evidence,
            analysis=analysis,
        )
    }


def _get_overview(case_id: str) -> CaseOverview:
    """Return a stored case or provide a useful tool error."""
    record = CASE_STORE.get(case_id)
    if record is None:
        raise ValueError(f"Case {case_id!r} was not found. Ingest evidence to create it.")
    return record["overview"]


@app.get("/.well-known/agent.json", include_in_schema=False)
def get_agent_manifest() -> dict[str, Any]:
    """Serve the Wellknown discovery manifest using standard FastAPI."""
    try:
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise HTTPException(status_code=500, detail="The agent discovery manifest is unavailable.") from error


@app.get("/health")
def health() -> dict[str, str]:
    """Return a basic service health response."""
    return {"status": "ok", "service": "AlibiTrace"}


@mcp.tool
def ingest_evidence(
    content: str,
    source_type: str,
    uploaded_by: str,
    case_id: str = "409",
    filename: str = "evidence.txt",
) -> dict[str, Any]:
    """Add a text source with upload metadata and a SHA256 provenance digest."""
    if not content.strip():
        raise ValueError("Evidence content must not be empty.")
    if not case_id.strip() or not source_type.strip() or not uploaded_by.strip():
        raise ValueError("Case ID, source type, and uploader are required.")
    if case_id in CASE_STORE:
        overview = _get_overview(case_id)
    else:
        overview = CaseOverview(case_id=case_id, title=f"Case {case_id}")
    source_id = f"EV-{hashlib.sha256((case_id + content).encode('utf-8')).hexdigest()[:12].upper()}"
    evidence = EvidenceItem(
        source_id=source_id,
        source_type=source_type,
        filename=filename,
        uploaded_at=datetime.now(timezone.utc),
        uploaded_by=uploaded_by,
        sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
        content=content,
    )
    existing = {item.sha256 for item in overview.evidence}
    if evidence.sha256 not in existing:
        overview = overview.model_copy(update={"evidence": overview.evidence + [evidence]})
        CASE_STORE[case_id] = {"overview": overview}
    return {
        "case_id": case_id,
        "evidence": evidence.model_dump(mode="json"),
        "already_present": evidence.sha256 in existing,
        "message": "Evidence stored with provenance metadata; run analysis before drawing conclusions.",
    }


@mcp.tool
def get_case_overview(case_id: str = "409") -> dict[str, Any]:
    """Return case metadata, source provenance, and any structured analysis."""
    return _get_overview(case_id).model_dump(mode="json")


@mcp.tool
def get_suspect_dossier(case_id: str, suspect_id: str) -> dict[str, Any]:
    """Return a specific dossier while preserving investigator-managed status."""
    overview = _get_overview(case_id)
    analysis = overview.analysis
    if analysis is None:
        raise ValueError(f"Case {case_id!r} has no analysis yet.")
    target = suspect_id.strip().casefold()
    for dossier in analysis.suspect_dossiers:
        if dossier.suspect_id.casefold() == target or dossier.name.casefold() == target:
            return dossier.model_dump(mode="json")
    raise ValueError(f"No dossier matching {suspect_id!r} exists in case {case_id!r}.")


@mcp.tool
def verify_timeline_in_sandbox(case_id: str = "409") -> dict[str, Any]:
    """Run source times through the isolated deterministic timeline auditor."""
    overview = _get_overview(case_id)
    events = overview.analysis.timeline_events if overview.analysis else []
    return run_timeline_audit(events).model_dump(mode="json")


@mcp.tool
def get_contradictions(case_id: str = "409") -> list[dict[str, Any]]:
    """List contradiction candidates with citation and human-review statuses."""
    overview = _get_overview(case_id)
    if overview.analysis is None:
        return []
    return [item.model_dump(mode="json") for item in overview.analysis.contradictions]


def _relationship_edges(overview: CaseOverview) -> list[RelationshipEdge]:
    """Construct weighted graph links from explicit dossier and event sources."""
    graph = nx.Graph()
    if overview.analysis is None:
        return []
    analysis = overview.analysis
    for index, event in enumerate(analysis.timeline_events):
        event_node = f"event:EVT-{index + 1:03d}"
        if event.actor != "Unknown":
            graph.add_edge(
                f"person:{event.actor}",
                event_node,
                relationship="appears in",
                source_ids={event.source_id},
                weight=1.0,
            )
        if event.location != "Unknown":
            graph.add_edge(
                event_node,
                f"location:{event.location}",
                relationship="located at",
                source_ids={event.source_id},
                weight=1.0,
            )
        if event.source_id != "Unknown":
            graph.add_edge(
                event_node,
                f"evidence:{event.source_id}",
                relationship="recorded in",
                source_ids={event.source_id},
                weight=1.0,
            )
    for dossier in analysis.suspect_dossiers:
        for source_id in dossier.sources_used:
            person = f"person:{dossier.name}"
            evidence = f"evidence:{source_id}"
            if graph.has_edge(person, evidence):
                graph[person][evidence]["weight"] += 1.0
            else:
                graph.add_edge(
                    person,
                    evidence,
                    relationship="referenced by",
                    source_ids={source_id},
                    weight=1.0,
                )
    return [
        RelationshipEdge(
            source=first,
            target=second,
            relationship=data["relationship"],
            weight=data["weight"],
            source_ids=sorted(data["source_ids"]),
        )
        for first, second, data in graph.edges(data=True)
    ]


@mcp.tool
def get_relationship_graph(case_id: str = "409") -> list[dict[str, Any]]:
    """Return typed, weighted relationships between people, events, and sources."""
    return [edge.model_dump(mode="json") for edge in _relationship_edges(_get_overview(case_id))]


def main() -> None:
    """Run either the FastAPI discovery service or the standalone MCP transport."""
    parser = argparse.ArgumentParser(description="Run the AlibiTrace FastAPI or MCP service.")
    parser.add_argument("--mcp", action="store_true", help="Run the FastMCP HTTP transport on port 8001.")
    arguments = parser.parse_args()
    if arguments.mcp:
        mcp.run(transport="http", host="0.0.0.0", port=8001)
    else:
        import uvicorn

        uvicorn.run(app, host="0.0.0.0", port=8000)


_initialize_case_store()


if __name__ == "__main__":
    main()
