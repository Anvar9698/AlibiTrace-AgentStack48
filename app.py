"""Streamlit human-in-the-loop forensic investigation dashboard."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

import networkx as nx
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from streamlit.errors import StreamlitSecretNotFoundError

from agent_engine import (
    AIAnalysisError,
    AIConfigurationError,
    analyze_evidence,
    validate_contradiction_citations,
)
from models import (
    CaseAnalysisUpdate,
    Contradiction,
    EvidenceItem,
    TimelineAuditResult,
)
from sandbox_runner import SandboxExecutionError, verify_timeline_in_sandbox


SAMPLE_CASE_PATH = Path(__file__).parent / "sample_case.json"
GEMINI_FALLBACK_MESSAGE = (
    "Gemini is temporarily unavailable. Showing verified demo investigation results."
)
STATUS_OPTIONS = ["Witness", "Person of Interest", "Key Suspect", "Cleared"]
NODE_COLORS = {
    "Person": "#60a5fa",
    "Location": "#34d399",
    "Evidence": "#fbbf24",
    "Event": "#c084fc",
}


def _load_sample_case() -> tuple[dict[str, Any], CaseAnalysisUpdate]:
    """Read and validate the checked-in demo records."""
    try:
        sample = json.loads(SAMPLE_CASE_PATH.read_text(encoding="utf-8"))
        evidence = [EvidenceItem.model_validate(item) for item in sample["evidence"]]
        analysis = CaseAnalysisUpdate.model_validate(sample["analysis"])
    except (OSError, json.JSONDecodeError, KeyError, ValueError) as error:
        raise RuntimeError(f"Unable to load the AlibiTrace demo case: {error}") from error
    evidence_by_id = {item.source_id: item for item in evidence}
    analysis = analysis.model_copy(
        update={
            "contradictions": [
                validate_contradiction_citations(item, evidence_by_id)
                for item in analysis.contradictions
            ]
        }
    )
    return {
        "case_id": sample["case_id"],
        "title": sample["title"],
        "summary": sample["summary"],
        "evidence": evidence,
    }, analysis


def _initialize_state() -> None:
    """Create the initial empty investigation in Streamlit session state."""
    defaults: dict[str, Any] = {
        "case_id": "case-new",
        "case_title": "New investigation",
        "case_summary": "Add source documents to begin a structured investigation.",
        "evidence": [],
        "analysis": None,
        "timeline_audit": None,
        "status_overrides": {},
        "demo_mode": False,
        "analysis_stale": False,
        "gemini_unavailable": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _gemini_api_key() -> str | None:
    """Read the Gemini credential from environment or Streamlit Cloud secrets."""
    environment_key = os.getenv("GEMINI_API_KEY")
    if environment_key:
        return environment_key
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY")
    except StreamlitSecretNotFoundError:
        return None
    return str(secret_key) if secret_key else None


def _sandcovery_api_key() -> str | None:
    """Read the optional sandbox credential from environment or app secrets."""
    environment_key = os.getenv("SANDCOVERY_API_KEY")
    if environment_key:
        return environment_key
    try:
        secret_key = st.secrets.get("SANDCOVERY_API_KEY")
    except StreamlitSecretNotFoundError:
        return None
    return str(secret_key) if secret_key else None


def _load_demo() -> None:
    """Replace the current session investigation with the source-backed demo."""
    case, analysis = _load_sample_case()
    st.session_state["case_id"] = case["case_id"]
    st.session_state["case_title"] = case["title"]
    st.session_state["case_summary"] = case["summary"]
    st.session_state["evidence"] = case["evidence"]
    st.session_state["analysis"] = analysis
    st.session_state["status_overrides"] = {}
    st.session_state["demo_mode"] = True
    st.session_state["analysis_stale"] = False
    st.session_state["gemini_unavailable"] = False
    st.session_state["timeline_audit"] = verify_timeline_in_sandbox(
        analysis.timeline_events,
        api_key=_sandcovery_api_key(),
    )


def _new_evidence(content: str, filename: str, source_type: str) -> EvidenceItem:
    """Create an evidence record with a content-derived provenance digest."""
    content_bytes = content.encode("utf-8")
    return EvidenceItem(
        source_id=f"EV-{uuid4().hex[:10].upper()}",
        source_type=source_type,
        filename=filename,
        uploaded_at=datetime.now(timezone.utc),
        uploaded_by=os.getenv("ALIBITRACE_UPLOADED_BY", "Local investigator"),
        sha256=hashlib.sha256(content_bytes).hexdigest(),
        content=content,
    )


def _add_evidence(item: EvidenceItem) -> bool:
    """Add a unique source and invalidate prior analysis when evidence changes."""
    evidence = list(st.session_state["evidence"])
    if any(existing.sha256 == item.sha256 for existing in evidence):
        return False
    evidence.append(item)
    st.session_state["evidence"] = evidence
    st.session_state["analysis_stale"] = True
    st.session_state["demo_mode"] = False
    st.session_state["gemini_unavailable"] = False
    return True


def _run_investigation() -> str | None:
    """Analyze evidence, or re-audit the loaded demo when no API key is set."""
    evidence: list[EvidenceItem] = st.session_state["evidence"]
    api_key = _gemini_api_key()
    st.session_state["gemini_unavailable"] = False
    if st.session_state["demo_mode"] and not api_key and not st.session_state["analysis_stale"]:
        analysis: CaseAnalysisUpdate = st.session_state["analysis"]
        evidence_by_id = {item.source_id: item for item in evidence}
        analysis = analysis.model_copy(
            update={
                "contradictions": [
                    validate_contradiction_citations(item, evidence_by_id)
                    for item in analysis.contradictions
                ]
            }
        )
        st.session_state["analysis"] = analysis
    else:
        try:
            analysis = analyze_evidence(st.session_state["case_id"], evidence, api_key)
        except (AIAnalysisError, AIConfigurationError, ValueError) as error:
            if isinstance(error, AIAnalysisError) and getattr(error, "status_code", None) == 503:
                _load_demo()
                st.session_state["gemini_unavailable"] = True
                return None
            return str(error)
        st.session_state["analysis"] = analysis
    try:
        st.session_state["timeline_audit"] = verify_timeline_in_sandbox(
            analysis.timeline_events,
            api_key=_sandcovery_api_key(),
        )
    except SandboxExecutionError as error:
        return str(error)
    st.session_state["analysis_stale"] = False
    st.session_state["gemini_unavailable"] = False
    return None


def _review_contradiction(
    contradiction_id: str,
    decision: Literal["Verified Finding", "Dismissed"],
) -> None:
    """Record a human decision while preserving source verification state."""
    analysis: CaseAnalysisUpdate = st.session_state["analysis"]
    updated: list[Contradiction] = []
    found = False
    for item in analysis.contradictions:
        if item.contradiction_id != contradiction_id:
            updated.append(item)
            continue
        found = True
        if decision == "Verified Finding" and not item.confidence.citation_verified:
            st.error("This citation does not match its sources and cannot be verified.")
            return
        updated.append(
            item.model_copy(
                update={
                    "review_status": decision,
                    "confidence": item.confidence.model_copy(
                        update={
                            "human_reviewed": True,
                            "confidence_reason": (
                                "An investigator reviewed and verified the source-grounded finding."
                                if decision == "Verified Finding"
                                else "An investigator reviewed and dismissed the finding."
                            ),
                        }
                    ),
                }
            )
        )
    if not found:
        st.error("The selected finding is no longer available.")
        return
    st.session_state["analysis"] = analysis.model_copy(update={"contradictions": updated})


def _badge(label: str, color: str) -> None:
    """Render a compact status badge using the dashboard's fixed palette."""
    st.markdown(
        f'<span style="display:inline-block;background:{color};color:#08111f;'
        f'padding:3px 9px;border-radius:12px;font-size:0.78rem;font-weight:700;">'
        f"{label}</span>",
        unsafe_allow_html=True,
    )


def _render_kpi_dashboard(
    evidence_count: int,
    analysis: CaseAnalysisUpdate | None,
    timeline_audit: TimelineAuditResult | None,
) -> None:
    """Render the four top-level investigation indicators."""
    suspect_count = len(analysis.suspect_dossiers) if analysis else 0
    contradiction_count = len(analysis.contradictions) if analysis else 0
    if timeline_audit is None:
        timeline_status, timeline_detail, status_class = "NOT RUN", "Audit pending", "neutral"
    elif timeline_audit.passed:
        timeline_status, timeline_detail, status_class = "PASS", "No explicit overlaps found", "positive"
    else:
        timeline_status, timeline_detail, status_class = "FAIL", "Source times overlap", "warning"

    metrics = [
        ("Evidence Count", str(evidence_count), "Source documents in this case", "blue"),
        ("Suspects", str(suspect_count), "Investigator-managed dossiers", "violet"),
        ("Contradictions", str(contradiction_count), "Findings awaiting human review", "amber"),
        ("Timeline Status", timeline_status, timeline_detail, status_class),
    ]
    cards = "".join(
        f'<div class="kpi-card kpi-{color_class}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="kpi-value">{value}</div>'
        f'<div class="kpi-detail">{detail}</div>'
        "</div>"
        for label, value, detail, color_class in metrics
    )
    st.markdown(f'<div class="kpi-grid">{cards}</div>', unsafe_allow_html=True)


def _graph_edges(analysis: CaseAnalysisUpdate) -> list[tuple[str, str, str, list[str]]]:
    """Build explainable links only from source references in the analysis."""
    edges: list[tuple[str, str, str, list[str]]] = []
    for index, event in enumerate(analysis.timeline_events):
        event_id = f"EVT-{index + 1:03d}"
        if event.actor != "Unknown":
            edges.append((f"person:{event.actor}", f"event:{event_id}", "appears in", [event.source_id]))
        if event.location != "Unknown":
            edges.append((f"event:{event_id}", f"location:{event.location}", "located at", [event.source_id]))
        if event.source_id != "Unknown":
            edges.append((f"event:{event_id}", f"evidence:{event.source_id}", "recorded in", [event.source_id]))
    for dossier in analysis.suspect_dossiers:
        for source_id in dossier.sources_used:
            edges.append((f"person:{dossier.name}", f"evidence:{source_id}", "referenced by", [source_id]))
    return edges


def _relationship_graph(analysis: CaseAnalysisUpdate) -> go.Figure:
    """Render an interactive deterministic network graph using Plotly."""
    graph = nx.Graph()
    for source, target, relationship, source_ids in _graph_edges(analysis):
        source_kind, source_label = source.split(":", 1)
        target_kind, target_label = target.split(":", 1)
        source_type = "Evidence" if source_kind == "evidence" else source_kind.title()
        target_type = "Evidence" if target_kind == "evidence" else target_kind.title()
        graph.add_node(source, label=source_label, kind=source_type)
        graph.add_node(target, label=target_label, kind=target_type)
        if graph.has_edge(source, target):
            graph[source][target]["weight"] += 1.0
            graph[source][target]["sources"].update(source_ids)
        else:
            graph.add_edge(source, target, relationship=relationship, weight=1.0, sources=set(source_ids))
    figure = go.Figure()
    if not graph.nodes:
        figure.add_annotation(text="Run an investigation to build the relationship graph.", showarrow=False)
        figure.update_layout(
            height=360,
            template="plotly_dark",
            font=dict(family="Inter, Segoe UI, sans-serif", color="#dce7f5"),
            margin=dict(l=10, r=10, t=10, b=10),
        )
        return figure

    positions = nx.spring_layout(graph, seed=17, weight="weight")
    edge_x: list[float | None] = []
    edge_y: list[float | None] = []
    edge_hover: list[str | None] = []
    for first, second, data in graph.edges(data=True):
        edge_x.extend([positions[first][0], positions[second][0], None])
        edge_y.extend([positions[first][1], positions[second][1], None])
        details = (
            f"{data['relationship']} · weight {data['weight']:g} · "
            f"sources {', '.join(sorted(data['sources'])) or 'Unknown'}"
        )
        edge_hover.extend([details, details, None])
    figure.add_trace(
        go.Scatter(
            x=edge_x,
            y=edge_y,
            mode="lines",
            line=dict(width=1.5, color="#6884a5"),
            text=edge_hover,
            hoverinfo="text",
            showlegend=False,
        )
    )
    for kind, color in NODE_COLORS.items():
        nodes = [node for node, data in graph.nodes(data=True) if data["kind"] == kind]
        if not nodes:
            continue
        figure.add_trace(
            go.Scatter(
                x=[positions[node][0] for node in nodes],
                y=[positions[node][1] for node in nodes],
                mode="markers+text",
                text=[graph.nodes[node]["label"] for node in nodes],
                textposition="top center",
                marker=dict(size=17, color=color, line=dict(width=1, color="#e2e8f0")),
                name=kind,
                customdata=nodes,
                textfont=dict(family="Inter, Segoe UI, sans-serif", size=12, color="#edf4ff"),
                hovertemplate="%{text}<extra>" + kind + "</extra>",
            )
        )
    figure.update_layout(
        height=400,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=22, r=22, t=24, b=24),
        font=dict(family="Inter, Segoe UI, sans-serif", color="#dce7f5"),
        legend=dict(
            orientation="h",
            y=-0.12,
            font=dict(size=11, color="#c4d2e3"),
            bgcolor="rgba(10, 22, 39, 0.7)",
        ),
        hoverlabel=dict(
            bgcolor="#13253d",
            bordercolor="#385271",
            font=dict(family="Inter, Segoe UI, sans-serif", color="#f4f8ff"),
        ),
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
        showlegend=True,
    )
    return figure


def _render_evidence_intake() -> None:
    """Render uploads, text intake, and provenance-aware source records."""
    st.subheader("Evidence Intake")
    uploaded_files = st.file_uploader(
        "Upload transcript or evidence files",
        type=["txt", "md", "csv", "log"],
        accept_multiple_files=True,
        help="Text files are kept in this investigation session and hashed for provenance.",
    )
    if uploaded_files:
        for uploaded in uploaded_files:
            try:
                content = uploaded.getvalue().decode("utf-8")
            except UnicodeDecodeError:
                st.error(f"{uploaded.name} is not valid UTF-8 text and was not added.")
                continue
            item = _new_evidence(content, uploaded.name, "Uploaded document")
            if _add_evidence(item):
                st.success(f"Added {uploaded.name}. Rerun the investigation to include it.")
            else:
                st.info(f"{uploaded.name} is already in the evidence locker.")

    with st.form("text_evidence_form", clear_on_submit=True):
        filename = st.text_input("Document name", value="investigator_note.txt")
        content = st.text_area("Paste evidence text", height=120, placeholder="Paste a transcript, note, or incident record...")
        submitted = st.form_submit_button("Add text to evidence locker", width="stretch")
    if submitted:
        if not content.strip():
            st.warning("Enter evidence text before adding it.")
        else:
            item = _new_evidence(content, filename.strip() or "evidence.txt", "Investigator text")
            if _add_evidence(item):
                st.success("Text added. Rerun the investigation to include it.")
            else:
                st.info("That exact document is already in the evidence locker.")

    st.markdown("**Evidence Locker**")
    evidence: list[EvidenceItem] = st.session_state["evidence"]
    if not evidence:
        st.caption("No evidence documents yet.")
    for item in evidence:
        with st.expander(f"{item.filename} · {item.source_id}"):
            st.caption(f"Type: {item.source_type} · Uploaded by: {item.uploaded_by}")
            st.caption(f"Uploaded: {item.uploaded_at.isoformat()}")
            st.code(f"SHA256: {item.sha256}", language=None)
            st.text_area(
                f"Source content — {item.source_id}",
                value=item.content,
                height=120,
                disabled=True,
                key=f"source-content-{item.source_id}",
            )


def _render_timeline(analysis: CaseAnalysisUpdate) -> None:
    """Show explicit source times and the isolated deterministic audit result."""
    st.markdown("**Unified Timeline**")
    result: TimelineAuditResult | None = st.session_state["timeline_audit"]
    if result is None:
        try:
            result = verify_timeline_in_sandbox(
                analysis.timeline_events,
                api_key=_sandcovery_api_key(),
            )
            st.session_state["timeline_audit"] = result
        except SandboxExecutionError as error:
            st.error(f"Timeline audit unavailable: {error}")
    if result:
        if result.passed:
            _badge("Timeline Audit: PASS", "#86efac")
        else:
            _badge("Timeline Audit: FAIL", "#fca5a5")
        if result.conflicts:
            for conflict in result.conflicts:
                st.warning(
                    f"{conflict.actor}: overlapping source times at "
                    f"{' and '.join(conflict.locations)} (sources {', '.join(conflict.source_ids)})."
                )
        for warning in result.warnings:
            st.caption(f"Uncertainty: {warning}")
    if not analysis.timeline_events:
        st.info("No source-grounded timeline events are available.")
        return
    rows = [
        {
            "Time as stated": event.time,
            "Person": event.actor,
            "Location": event.location,
            "Source": event.source_id,
            "Uncertainties": (
                "Time unavailable; see case uncertainties."
                if event.time.casefold() == "unknown"
                else "None recorded on this event."
            ),
        }
        for event in analysis.timeline_events
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


def _render_contradictions(analysis: CaseAnalysisUpdate) -> None:
    """Show citation checks and collect mandatory human review decisions."""
    st.subheader("Contradiction Review Queue")
    if not analysis.contradictions:
        st.info("No contradiction candidates have been surfaced.")
        return
    for contradiction in analysis.contradictions:
        with st.container(border=True, key=f"contradiction-card-{contradiction.contradiction_id}"):
            st.markdown(f"**{contradiction.review_status}**")
            if not contradiction.confidence.citation_verified:
                _badge("🔴 Source Mismatch", "#fca5a5")
            elif contradiction.review_status == "Verified Finding" and contradiction.confidence.human_reviewed:
                _badge("🟢 Verified", "#86efac")
            elif contradiction.review_status == "Dismissed":
                _badge("Dismissed", "#cbd5e1")
            else:
                _badge("🟡 Requires Review", "#fde68a")
            st.caption(f"Verification: {contradiction.verification_status}")
            st.markdown(f'**Claim quote** · `{contradiction.source_id}`')
            st.markdown(f"> {contradiction.claim_quote}")
            st.markdown(f'**Contradicting fact** · `{contradiction.contradicting_source_id}`')
            st.markdown(f"> {contradiction.contradicting_fact}")
            st.caption(contradiction.explanation or "This source comparison requires investigator interpretation.")
            if contradiction.uncertainties:
                st.caption("Uncertainties: " + "; ".join(contradiction.uncertainties))
            verify_col, dismiss_col = st.columns(2)
            with verify_col:
                if st.button(
                    "Verify Finding",
                    key=f"verify-{contradiction.contradiction_id}",
                    disabled=not contradiction.confidence.citation_verified,
                    width="stretch",
                ):
                    _review_contradiction(contradiction.contradiction_id, "Verified Finding")
                    st.rerun()
            with dismiss_col:
                if st.button(
                    "Dismiss",
                    key=f"dismiss-{contradiction.contradiction_id}",
                    width="stretch",
                ):
                    _review_contradiction(contradiction.contradiction_id, "Dismissed")
                    st.rerun()


def _render_dossiers(analysis: CaseAnalysisUpdate) -> None:
    """Show editable allowed statuses and source-aware person summaries."""
    st.subheader("Suspect Dossiers")
    if not analysis.suspect_dossiers:
        st.info("Dossiers will appear after analysis identifies people in the evidence.")
        return
    for dossier in analysis.suspect_dossiers:
        with st.expander(dossier.name, expanded=True):
            current_status = st.session_state["status_overrides"].get(dossier.suspect_id, dossier.status)
            selected = st.selectbox(
                "Investigator-managed status",
                STATUS_OPTIONS,
                index=STATUS_OPTIONS.index(current_status),
                key=f"status-{dossier.suspect_id}",
            )
            st.session_state["status_overrides"][dossier.suspect_id] = selected
            st.markdown("**Known statements**")
            if dossier.known_statements:
                for statement in dossier.known_statements:
                    st.markdown(f"- {statement}")
            else:
                st.caption("No statements attributed in the available sources.")
            st.markdown("**Statement changes**")
            if dossier.statement_changes:
                for change in dossier.statement_changes:
                    st.markdown(f"- {change}")
            else:
                st.caption("No variation identified.")
            st.markdown("**Timeline**")
            person_events = [event for event in analysis.timeline_events if event.actor.casefold() == dossier.name.casefold()]
            if person_events:
                for event in person_events:
                    st.caption(f"{event.time} · {event.location} · {event.source_id}")
            else:
                st.caption("No timeline entries available.")
            st.markdown("**Recommended follow-up questions**")
            if dossier.recommended_follow_up_questions:
                for question in dossier.recommended_follow_up_questions:
                    st.markdown(f"- {question}")
            else:
                st.caption("No follow-up questions were generated.")
            uncertainties = dossier.uncertainties or ["No additional uncertainty recorded."]
            st.markdown("**Uncertainties**")
            for uncertainty in uncertainties:
                st.caption(f"• {uncertainty}")
            st.caption("Sources: " + (", ".join(dossier.sources_used) or "None linked"))


def main() -> None:
    """Build and run the three-column AlibiTrace investigation dashboard."""
    load_dotenv()
    st.set_page_config(page_title="AlibiTrace | Investigation Board", page_icon="🔎", layout="wide")
    _initialize_state()
    st.markdown(
        """
        <style>
        :root {
            color-scheme: dark;
            --page: #071321;
            --panel: #0d1c2e;
            --panel-raised: #11233a;
            --panel-border: #263d58;
            --text-primary: #f1f6fd;
            --text-secondary: #c1d0e2;
            --text-muted: #9db0c7;
            --accent: #73b5ff;
        }
        html, body, [class*="css"], [data-testid="stAppViewContainer"] {
            font-family: Inter, "Segoe UI", Arial, sans-serif;
        }
        .stApp {
            color: var(--text-primary);
            background:
                radial-gradient(ellipse at 18% 0%, rgba(32, 89, 143, .18), transparent 34rem),
                var(--page);
        }
        [data-testid="stHeader"] { background: rgba(7, 19, 33, .92); }
        [data-testid="stAppViewContainer"] { color: var(--text-primary); }
        [data-testid="stMain"] { background: transparent; }
        [data-testid="stMainBlockContainer"] {
            max-width: 1680px;
            padding: 2rem 2.25rem 3rem;
        }
        h1, h2, h3, h4, h5, h6, [data-testid="stMarkdownContainer"] strong {
            color: var(--text-primary) !important;
            letter-spacing: -.025em;
        }
        h1 { font-size: 2.15rem !important; font-weight: 750 !important; }
        h2 { font-size: 1.45rem !important; font-weight: 700 !important; }
        h3 { font-size: 1.12rem !important; font-weight: 700 !important; }
        p, li, label, [data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"] {
            color: var(--text-secondary);
            line-height: 1.58;
        }
        [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
        small, .stCaption {
            color: var(--text-muted) !important;
            font-size: .82rem;
        }
        [data-testid="stCaptionContainer"], .stCaption, small {
            opacity: 1 !important;
        }
        blockquote {
            border-left-color: #6da9e8 !important;
            color: var(--text-secondary) !important;
            opacity: 1 !important;
        }
        blockquote p { color: var(--text-secondary) !important; opacity: 1 !important; }
        [data-testid="stMetricLabel"], [data-testid="stMetricValue"],
        [data-testid="stMetricDelta"] { color: var(--text-primary) !important; }
        [data-testid="stMetric"] {
            min-height: 104px;
            padding: 1rem 1.1rem;
            border: 1px solid var(--panel-border);
            border-radius: 14px;
            background: linear-gradient(145deg, #11243a, #0d1b2c);
            box-shadow: 0 12px 30px rgba(0, 0, 0, .14);
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: var(--panel-border) !important;
            border-radius: 14px !important;
            background: rgba(13, 28, 46, .78);
        }
        [class*="st-key-contradiction-card-"] {
            margin-bottom: .9rem;
            padding: .85rem 1rem !important;
            border: 1px solid #9a652e !important;
            border-left: 4px solid #f2b65d !important;
            border-radius: 14px;
            background: linear-gradient(145deg, rgba(73, 48, 28, .46), rgba(17, 31, 49, .96));
            box-shadow: 0 10px 28px rgba(0, 0, 0, .2), inset 3px 0 #f4b65d;
        }
        [data-testid="stExpander"] {
            overflow: hidden;
            border: 1px solid var(--panel-border);
            border-radius: 12px;
            background: rgba(13, 28, 46, .7);
        }
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary span,
        [data-testid="stExpander"] summary p {
            color: var(--text-primary) !important;
            font-weight: 650;
        }
        [data-testid="stExpander"] details[open] > summary {
            border-bottom: 1px solid var(--panel-border);
            background: rgba(17, 35, 58, .72);
        }
        [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
        [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        [data-testid="stFileUploader"] section {
            color: var(--text-primary) !important;
            border-color: #36506e !important;
            background: #0a192a !important;
        }
        [data-baseweb="popover"], [role="listbox"], [role="option"] {
            color: var(--text-primary) !important;
            border-color: #36506e !important;
            background: #102139 !important;
        }
        input::placeholder, textarea::placeholder { color: #a4b5c9 !important; opacity: 1; }
        [data-testid="stCode"] {
            border: 1px solid var(--panel-border);
            border-radius: 9px;
            background: #081625;
        }
        [data-testid="stDataFrame"] {
            overflow: hidden;
            border: 1px solid var(--panel-border);
            border-radius: 12px;
        }
        [data-testid="stAlert"] {
            border: 1px solid var(--panel-border);
            border-radius: 12px;
        }
        [data-testid="stAlert"] p { color: #f0f5fc !important; }
        [data-testid="stButton"] button {
            min-height: 2.55rem;
            border: 1px solid #385574;
            border-radius: 10px;
            background: #142a43;
            color: #edf5ff;
            font-weight: 650;
            transition: border-color .16s ease, background .16s ease, transform .16s ease;
        }
        [data-testid="stButton"] button:hover {
            border-color: #77b8ff;
            background: #1a3859;
            color: #fff;
            transform: translateY(-1px);
        }
        [data-testid="stButton"] button[kind="primary"] {
            border-color: #559cea;
            background: linear-gradient(110deg, #1d5e9d, #2476b9);
            color: #fff;
        }
        [data-testid="stButton"] button:disabled {
            border-color: #26394d;
            background: #142235;
            color: #a1b0c1;
        }
        [data-testid="stHorizontalBlock"] { gap: 1.1rem; }
        [data-testid="stMarkdownContainer"] hr {
            margin: 1.35rem 0;
            border-color: #26394f;
        }
        .kpi-card {
            min-height: 116px;
            padding: 1rem 1.1rem;
            border: 1px solid #29415e;
            border-top: 3px solid #5ba6f2;
            border-radius: 15px;
            background: linear-gradient(145deg, rgba(17, 36, 58, .98), rgba(11, 26, 43, .98));
            box-shadow: 0 14px 34px rgba(0, 0, 0, .18);
        }
        .kpi-violet { border-top-color: #aa91ff; }
        .kpi-amber { border-top-color: #f2b75e; }
        .kpi-positive { border-top-color: #51d3a0; }
        .kpi-warning { border-top-color: #f08a62; }
        .kpi-neutral { border-top-color: #7d9bb9; }
        .kpi-label {
            color: #b7c8dc;
            font-size: .77rem;
            font-weight: 700;
            letter-spacing: .085em;
            text-transform: uppercase;
        }
        .kpi-value {
            margin-top: .3rem;
            color: #f5f8fe;
            font-size: 1.9rem;
            font-weight: 750;
            letter-spacing: -.04em;
            line-height: 1.2;
        }
        .kpi-detail {
            margin-top: .35rem;
            color: #adbed2;
            font-size: .8rem;
            line-height: 1.35;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 1rem;
        }
        @media (max-width: 900px) {
            [data-testid="stMainBlockContainer"] { padding: 1.3rem 1rem 2rem; }
            h1 { font-size: 1.8rem !important; }
            .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        }
        @media (max-width: 520px) {
            .kpi-grid { grid-template-columns: 1fr; }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.title("🔎 AlibiTrace")
    st.caption("Human-supervised forensic investigation · source-grounded findings · no automated verdicts")
    st.markdown(f"### Case #{st.session_state['case_id']} · {st.session_state['case_title']}")
    st.write(st.session_state["case_summary"])
    _render_kpi_dashboard(
        evidence_count=len(st.session_state["evidence"]),
        analysis=st.session_state["analysis"],
        timeline_audit=st.session_state["timeline_audit"],
    )
    st.markdown("---")

    left, center, right = st.columns([1.0, 1.5, 1.15], gap="large")
    with left:
        if st.button("🚀 Load Demo Investigation", width="stretch"):
            try:
                _load_demo()
            except (RuntimeError, SandboxExecutionError) as error:
                st.error(str(error))
            else:
                st.rerun()
        st.markdown("---")
        _render_evidence_intake()

    with center:
        st.subheader("Interactive Investigation Board")
        st.caption(
            "When GEMINI_API_KEY is configured, Run Investigation sends evidence text to Google Gemini. "
            "The preloaded demo findings are displayed locally."
        )
        run_disabled = not st.session_state["evidence"]
        if st.button("▶ Run Investigation", disabled=run_disabled, type="primary", width="stretch"):
            with st.spinner("Checking sources and running deterministic timeline audit..."):
                message = _run_investigation()
            if message:
                st.error(message)
            elif not st.session_state["gemini_unavailable"]:
                st.success("Investigation update is ready for human review.")
        if st.session_state["gemini_unavailable"]:
            st.warning(GEMINI_FALLBACK_MESSAGE)
        if st.session_state["analysis_stale"]:
            st.warning("New evidence has been added. Rerun the investigation to include it.")

        analysis: CaseAnalysisUpdate | None = st.session_state["analysis"]
        if analysis is None:
            st.info("Load the demo or add evidence and run an investigation to populate the board.")
        else:
            st.markdown("**Relationship Graph**")
            st.caption("Hover over a connection to inspect its relationship, weight, and source IDs.")
            st.plotly_chart(_relationship_graph(analysis), width="stretch")
            _render_timeline(analysis)
            st.markdown("**Missing information and uncertainties**")
            unknowns = list(
                dict.fromkeys(
                    analysis.missing_information_and_uncertainties + analysis.uncertainties
                )
            )
            for uncertainty in unknowns or ["No additional uncertainties recorded."]:
                st.markdown(f"- {uncertainty}")
            if analysis.sources_used:
                st.caption("Analysis sources: " + ", ".join(analysis.sources_used))

    with right:
        analysis = st.session_state["analysis"]
        if analysis is None:
            st.subheader("Contradiction Review Queue")
            st.info("Source-grounded findings will appear here.")
        else:
            _render_contradictions(analysis)

    st.markdown("---")
    analysis = st.session_state["analysis"]
    if analysis is not None:
        _render_dossiers(analysis)
    st.caption(
        "AlibiTrace organizes evidence and uncertainty. Investigators retain control of every review decision."
    )


if __name__ == "__main__":
    main()
