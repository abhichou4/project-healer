# Project Healer

An AI-powered autonomous SRE agent that diagnoses and resolves application incidents using a multi-agent architecture built on Claude.

## Architecture

```
Incoming Incident
      ↓
┌─────────────────────┐
│  Healer Orchestrator │  — triage, routing, mode enforcement
└─────────────────────┘
        ↓ routes to:
   ┌────────────────────┐     ┌─────────────────────┐
   │  Resolver Sub-Agent│     │  Bug Fixer Sub-Agent │
   │  (known incidents) │     │  (novel code bugs)   │
   └────────────────────┘     └─────────────────────┘
   Searches operational KB     Reads codebase on GitHub,
   and executes stored          generates fix, opens PR
   resolution recipes
```

- **UC-A**: Known incidents are matched against a knowledge base and resolved automatically (e.g. fix a billing charge end date via API call)
- **UC-B**: Novel bugs are investigated in code, a patch is generated, and a GitHub PR is raised for human review

## Prerequisites

- Python 3.10+
- An Anthropic API key
- A GitHub Personal Access Token (with `repo` scope)

## Setup

### 1. Clone / navigate to the project

```bash
cd project-healer
```

### 2. Create and activate a virtual environment

```bash
python3 -m venv venv
source venv/bin/activate        # macOS / Linux / WSL
# venv\Scripts\activate         # Windows CMD
# venv\Scripts\Activate.ps1     # Windows PowerShell
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> First run downloads the `all-MiniLM-L6-v2` sentence-transformer model (~90 MB) and builds the ChromaDB knowledge index. This is a one-time step.

### 4. Configure environment variables

A `.env` file should already be present with your keys. If not, create one:

```bash
cp .env.example .env
```

Then fill in:

```
ANTHROPIC_API_KEY=sk-ant-...
GITHUB_TOKEN=ghp_...
GITHUB_REPO=abhichou4/healer-demo-app
SLACK_WEBHOOK_URL=          # optional
```

### 5. Set up the GitHub demo repo (required for UC-B)

This creates `abhichou4/healer-demo-app` and pushes the sample Java source files that the Bug Fixer agent will read and patch.

```bash
python3 setup_github.py
```

> Only needs to be run once. Skip if the repo already exists.

## Running the server

```bash
uvicorn api.main:app --reload --port 8000
```

Then open `ui/index.html` in your browser.

## Demo

The UI has two **Fire Scenario** buttons at the bottom:

| Button | What happens |
|---|---|
| **UC-A: Billing Failure** | Orchestrator finds `INC-2024-083` at high confidence → Resolver calls the billing fix API → verifies charge is active |
| **UC-B: NullPointerException** | Orchestrator finds no match → Bug Fixer reads `OrderService.java:142` on GitHub → generates null-guard fix → opens a real PR |

Use the **ASK / EDIT** toggle to switch modes:
- **ASK** — agent advises only, no actions executed
- **EDIT** — agent executes resolutions and raises PRs autonomously

The **Kill Switch** immediately halts all autonomous actions.

## Project structure

```
project-healer/
├── .env                    # API keys (not committed)
├── requirements.txt
├── state.py                # Global mode state + loop-guard counters
├── setup_github.py         # One-time GitHub repo setup
│
├── knowledge/
│   ├── incidents/          # Past incidents with resolution recipes (JSON)
│   └── runbooks/           # Operational runbooks (Markdown)
│
├── skills/
│   ├── knowledge_search.py # ChromaDB RAG over operational knowledge base
│   ├── resolution_executor.py  # Executes resolution recipes (API/script/restart)
│   ├── code_search.py      # GitHub file reading and code search
│   ├── pr_creator.py       # GitHub branch + PR creation
│   └── audit.py            # SQLite audit log
│
├── agents/
│   ├── orchestrator.py     # Main Healer agent — triage and routing
│   ├── resolver.py         # Known Incident Resolver sub-agent
│   └── bug_fixer.py        # Code Bug Fixer sub-agent
│
├── api/
│   └── main.py             # FastAPI server + stub billing endpoints
│
├── scenarios/
│   ├── uc_a_billing.json   # UC-A trigger payload
│   └── uc_b_nullpointer.json  # UC-B trigger payload
│
└── ui/
    └── index.html          # Single-file dashboard
```

## API endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/incident` | Submit an incident event |
| `GET` | `/incidents` | List all incidents |
| `GET` | `/incidents/{id}` | Full incident detail + audit trail |
| `GET` | `/mode` | Current mode (ASK/EDIT/KILLED) |
| `POST` | `/mode` | Set mode: `{"mode": "EDIT"}` |
| `POST` | `/kill-switch` | Halt all autonomous actions |
| `POST` | `/reset` | Reset to ASK mode |
