<div align="center">

# AlibiTrace

### Human-in-the-Loop Forensic Investigation AI Agent + MCP Toolkit

**Turn scattered investigation records into a source-grounded case board—with every finding visible, reviewable, and under human control.**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
[![FastAPI](https://img.shields.io/badge/FastAPI-discovery-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![MCP](https://img.shields.io/badge/MCP-FastMCP-5446A7)](https://modelcontextprotocol.io/)
[![Gemini](https://img.shields.io/badge/Gemini-2.5%20Flash-4285F4?logo=googlegemini&logoColor=white)](https://ai.google.dev/)
[![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Agent Stack 48 · Specialized Agents · MCP Toolkits · Human + AI Collaboration**

</div>

---

## Project Highlights

- **Evidence-first analysis:** structured findings carry evidence source IDs and explicit uncertainties.
- **Citation checks in code:** claim and counterclaim quotes are checked against the cited source text.
- **Deterministic timeline auditing:** Python—not an LLM—parses stated times and checks overlapping locations in a subprocess.
- **Human approval by design:** findings enter the queue as **Pending Review**; an investigator decides whether to verify or dismiss them.
- **Agent-ready toolkit:** six FastMCP tools expose evidence intake, dossiers, timeline audits, contradictions, and relationship data.
- **Judge-ready demo:** one click loads Case #409 with three evidence documents, three people, a citation-checked contradiction, a statement variation, an unknown timestamp, and a timeline conflict.

> **Elevator pitch:** AlibiTrace is a human-supervised investigation agent that turns interviews, witness statements, and records into a navigable case board. Gemini structures source-grounded material; deterministic Python checks citations and timelines; MCP makes investigation tools available to agents. AlibiTrace surfaces uncertainty and questions—not verdicts—and leaves every review decision to an investigator.

## Live Demo

[Launch AlibiTrace](https://alibitrace-agentstack48.streamlit.app)

## Screenshot Gallery

### Dashboard Overview

![AlibiTrace dashboard overview showing the Case 409 KPI cards and dark-blue investigation workspace](docs/screenshots/dashboard-overview.png)

The case landing view summarizes evidence, people, contradictions, and timeline status at a glance.

### Investigation Board

![AlibiTrace investigation board with evidence intake, relationship graph, and contradiction review queue](docs/screenshots/investigation-board.png)

Explore source-linked relationships alongside evidence intake and findings awaiting investigator review.

### Human Review Workflow

![AlibiTrace contradiction card with source quotations and Verify Finding or Dismiss actions](docs/screenshots/human-review-workflow.png)

Compare both cited passages and explicitly verify or dismiss a finding; candidates remain pending until reviewed.

### Suspect Dossier

![AlibiTrace expanded suspect dossier showing status, statements, statement changes, and timeline entries](docs/screenshots/suspect-dossier.png)

Review an investigator-managed status, known statements, changes, and source-linked timeline details.

### Timeline and Uncertainties

![AlibiTrace timeline table with stated times, locations, sources, and missing-information notes](docs/screenshots/timeline-and-uncertainties.png)

Inspect source-stated times and locations together with explicit unknowns and missing information.

## Problem

Investigators spend valuable time manually comparing interviews, witness statements, access logs, audit records, and incident reports. Relevant details can be spread across formats, timestamps may be incomplete, accounts may change, and a promising discrepancy can be difficult to trace back to the original source.

Conventional workflows are challenging because:

- Evidence arrives in inconsistent, text-heavy documents.
- Timeline comparisons and cross-document review take repeated manual effort.
- A paraphrase can accidentally be mistaken for a source quotation.
- Missing timestamps and uncertain recollections can disappear in a polished summary.
- Automated conclusions can overstate what incomplete evidence actually supports.

## How AlibiTrace Helps

AlibiTrace extracts structured, source-linked investigation material into a case board: people, locations, stated times, dossiers, statement variations, candidate contradictions, and neutral follow-up questions. It checks quotations against their cited sources and audits explicit timeline overlaps in deterministic Python. Investigators inspect the supporting evidence and decide what to do next. **The system does not determine guilt or innocence.**

## Key Features

- **Evidence intake and provenance:** upload text files or paste notes; record source type, uploader, upload time, and SHA-256 content digest.
- **Structured AI extraction:** use Gemini 2.5 Flash with a Pydantic response contract for entities, timeline statements, dossiers, statement evolution, contradictions, and follow-up questions.
- **Interactive investigation board:** explore a NetworkX relationship graph, source-linked timeline, and missing-information summary.
- **Dynamic suspect dossiers:** inspect known statements, statement changes, timeline entries, uncertainties, and non-leading follow-up questions. Investigators control each person's allowed status.
- **Human review queue:** inspect the source quotation and cited counter-fact, then choose **Verify Finding** or **Dismiss**.
- **Agent discovery:** serve `/.well-known/agent.json` from FastAPI and expose six tools through FastMCP.
- **No-key demo:** load the bundled Meridian BioLabs case without configuring Gemini.

## Why This Is an AI Agent (Not Just RAG)

AlibiTrace combines a model with a bounded investigation workflow and callable tools; it is more than retrieving passages and composing an answer.

1. **Evidence ingestion** creates source records with provenance rather than treating uploaded documents as anonymous context.
2. **Structured extraction** turns source material into typed entities, events, dossier updates, statement variations, and candidate questions.
3. **Uncertainty tracking** preserves unknown values and missing evidence instead of filling gaps with guesses.
4. **Tool usage** exposes case operations through MCP so compatible external agents can retrieve and audit structured records.
5. **Timeline auditing** delegates clock parsing and overlap checks to a deterministic, isolated Python worker—not to a language model.
6. **Human verification loop** holds contradiction candidates in a review queue until an investigator explicitly verifies or dismisses them.

## Human-in-the-Loop Workflow

```text
Add evidence → Review provenance → Run structured analysis → Check sources and timeline
        → Investigator chooses Verify Finding or Dismiss → Continue investigation
```

- Every candidate starts as **Pending Review**.
- A citation mismatch is labeled **Unverified Citation — Check Source** and cannot be verified through the dashboard.
- A valid quotation establishes only that the cited text is present; it does not prove which account is accurate.
- Investigators may manually set a person's status to **Witness**, **Person of Interest**, **Key Suspect**, or **Cleared**.
- The Streamlit session stores evidence and review state in memory. It is not durable case-management storage.

## Anti-Hallucination Architecture

### Verbatim Citation Verification

The deterministic validator normalizes whitespace, line breaks, and punctuation before checking both the claim quote and contradicting fact against their respective source documents. Missing sources or unmatched text produce **Unverified Citation — Check Source**. A candidate is never represented as source-verified when either quotation fails.

### Timeline Audit Engine

The model is instructed to extract only `actor`, stated `time`, `location`, and `source_id`. The Python sandbox parses supported explicit timestamps and intervals, then checks whether the same actor has overlapping times at different known locations. Unknown or unparseable times produce warnings; no time is invented or inferred. The audit identifies a discrepancy for human review, not a conclusion about a person.

### Explicit Uncertainty and No-Verdict Policy

Missing information is recorded on the analysis rather than silently completed. The interface offers no guilt/innocence decision, probability of guilt, or conviction prediction. Person statuses are limited to **Witness**, **Person of Interest**, **Key Suspect**, and **Cleared**; status changes are investigator-controlled.

## Project Architecture

```mermaid
flowchart LR
    Sources[Evidence Sources<br/>interviews · statements · logs]
    UI[Streamlit Case Board]
    Ingest[Evidence Ingestion<br/>provenance · SHA-256]
    AI[AI Extraction Engine<br/>Gemini 2.5 Flash · Pydantic]
    Citation[Citation Verification Layer<br/>normalized verbatim matching]
    Sandbox[Sandbox Timeline Audit<br/>deterministic Python subprocess]
    Review[Human Review Queue<br/>Verify Finding · Dismiss]
    CaseBoard[Case Board<br/>dossiers · graph · timeline]
    MCP[MCP Server<br/>FastMCP tools]
    Agents[External MCP Agents]
    Discovery[FastAPI Agent Discovery<br/>/.well-known/agent.json]

    Sources --> UI --> Ingest --> AI --> Citation --> Sandbox --> Review
    Review --> CaseBoard
    CaseBoard --> MCP --> Agents
    Ingest -. source records .-> MCP
    Sandbox -. deterministic audit .-> MCP
    Discovery -. manifest .-> Agents
    Review -. investigator decision .-> CaseBoard
```

`app.py` renders the Streamlit dashboard. `agent_engine.py` builds a Gemini-compatible JSON Schema from the existing Pydantic models, validates structured responses, and checks citations locally. `sandbox_runner.py` performs deterministic timeline checks in a bounded subprocess. `mcp_server.py` serves both the FastAPI discovery endpoint and a separately launched FastMCP service.

## Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.11+ |
| Dashboard | Streamlit |
| API and discovery | FastAPI, Uvicorn |
| Agent tools | FastMCP / Model Context Protocol |
| Structured AI extraction | Google GenAI SDK, Gemini 2.5 Flash |
| Typed contracts | Pydantic v2 |
| Relationship graph and visualization | NetworkX, Plotly |
| Environment configuration | python-dotenv |

## MCP Tools

The FastMCP server exposes these six tools:

| Tool | What it does |
|---|---|
| `ingest_evidence` | Store text with source type, uploader, timestamp, and SHA-256 provenance. |
| `get_case_overview` | Retrieve evidence provenance and the current structured case analysis. |
| `get_suspect_dossier` | Retrieve a dossier by person name or dossier ID. |
| `verify_timeline_in_sandbox` | Run the deterministic local timeline audit in a subprocess. |
| `get_contradictions` | Retrieve contradiction candidates with citation and review states. |
| `get_relationship_graph` | Retrieve weighted, source-linked relationships between people, events, places, and evidence. |

The demo case is initialized in the MCP server process. MCP-ingested records and Streamlit session data are process-local and are **not synchronized** between the two services.

## Verbatim Citation Verification

Every contradiction candidate contains `claim_quote`, `contradicting_fact`, `source_id`, and `contradicting_source_id`. `validate_verbatim_quote()` performs deterministic normalized text matching against the evidence content. Both sides must match their cited sources to receive **Verified Citation**. Human verification remains a separate decision.

## Dynamic Suspect Dossiers

Dossiers organize source-attributed statements, statement changes, relevant timeline entries, uncertainties, and suggested neutral questions. They are a working view of the records—not a risk score or judgment. The interface allows an investigator to update the person's status from the four permitted labels.

## Installation

Requires Python 3.11 or newer.

```bash
git clone https://github.com/Anvar9698/CityShieldAI.git
cd CityShieldAI
python -m venv .venv
```

Activate the virtual environment, then install the project dependencies:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

## Environment Variables

Copy `.env.example` to `.env` for local use and set the values you need:

| Variable | Required | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | For new Gemini analysis | Authenticates structured analysis with `gemini-2.5-flash`. |
| `SANDCOVERY_API_KEY` | No | Passed to the isolated local worker when supplied. The local sandbox does not make an outbound Sandcovery API request. |

The demo loads without either key. When Gemini analysis is run with `GEMINI_API_KEY` configured, selected evidence text is sent to Google's Gemini API. Only submit material whose handling is authorized. Do not commit `.env` or real credentials.

## Running Streamlit

From the repository root:

```bash
streamlit run app.py
```

Click **🚀 Load Demo Investigation** to populate Case #409. New evidence analysis requires `GEMINI_API_KEY`; the bundled demo's existing analysis can be reviewed without it.

## Running the MCP Server

Start the Streamable HTTP MCP service in a separate terminal:

```bash
python mcp_server.py --mcp
```

The MCP endpoint is `http://localhost:8001/mcp`. This service runs separately from Streamlit.

## Wellknown Agent Discovery

Start the FastAPI service separately:

```bash
uvicorn mcp_server:app --host 0.0.0.0 --port 8000
```

Request `http://localhost:8000/.well-known/agent.json` for the agent manifest. It describes the agent, purpose, MCP tools, endpoints, safety guardrails, and human-approval workflow. The endpoint uses standard FastAPI; no third-party Wellknown SDK is required.

## Sandcovery-Compatible Sandbox Auditing

`sandbox_runner.py` offers deterministic local timeline auditing with subprocess isolation and a timeout. It passes `SANDCOVERY_API_KEY` into the child process environment when configured, but does not claim integration with an undocumented Sandcovery API or SDK. The local Python audit remains the source of all timeline calculations.

## 60-Second Judge Demo

1. **Load Demo Investigation** — populate the Meridian BioLabs case and inspect its four KPI cards.
2. **Run Investigation** — exercise the demo audit, or run Gemini structured analysis when a key is configured.
3. **Review Contradiction** — compare the quoted claim with the cited access-log fact.
4. **Verify Finding** — record an investigator's explicit review decision.
5. **Explore Dossiers** — review statements, changes, uncertainties, and follow-up questions for three people.
6. **Review Timeline Audit** — inspect the source-time overlap and the witness's missing timestamp.

The included case is illustrative; its records do not establish which account is accurate.

## Screenshots

The [Screenshot Gallery](#screenshot-gallery) above contains five captures from the running demo.

## Repository Structure

```text
.
├── .env.example
├── .gitignore
├── .streamlit/
│   └── config.toml
├── .well-known/
│   └── agent.json
├── README.md
├── LICENSE
├── agent_engine.py
├── app.py
├── mcp_server.py
├── models.py
├── requirements.txt
├── sample_case.json
├── sandbox_runner.py
├── docs/
│   └── screenshots/
│       ├── dashboard-overview.png
│       ├── human-review-workflow.png
│       ├── investigation-board.png
│       ├── suspect-dossier.png
│       └── timeline-and-uncertainties.png
└── frontend/
    ├── package.json
    └── src/
        ├── App.tsx
        └── ...
```

The `frontend/` directory is the repository's pre-existing CityShieldAI React prototype and is separate from the AlibiTrace Python application.

## Future Improvements

- Add durable, access-controlled case storage with retention and deletion policies.
- Add investigator-authored audit history for review decisions and status changes.
- Add focused automated tests for source parsing, citation edge cases, and timeline formats.
- Capture and publish the four AlibiTrace dashboard screenshots listed above.
- Evaluate extraction quality with a documented, privacy-safe benchmark and human review.
- Add deployment orchestration for running the dashboard, discovery API, and MCP service as separate processes.

## License

AlibiTrace is released under the [MIT License](LICENSE).

## Acknowledgements

- [Google Gemini](https://ai.google.dev/) and the [Google GenAI Python SDK](https://github.com/googleapis/python-genai) for structured extraction.
- [Model Context Protocol](https://modelcontextprotocol.io/) and [FastMCP](https://gofastmcp.com/) for interoperable agent tools.
- The maintainers of Streamlit, FastAPI, Pydantic, NetworkX, and Plotly.
- The Agent Stack 48 hackathon community for the opportunity to explore specialized agents and human-AI collaboration.

---

**Safety note:** AlibiTrace is an evidence-organization and review aid, not a forensic authority, legal service, or substitute for professional investigation. Verify source material and follow applicable privacy, evidence-handling, and legal requirements.
