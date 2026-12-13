# ResolveAI Pro

## Autonomous AI Product & Engineering Agent

ResolveAI Pro is an intelligent platform that autonomously investigates business issues, proposes software fixes, generates product requirements, and manages engineering workflows with human oversight.

## Key Features

- Autonomous issue investigation and classification
- Hybrid LLM architecture using Groq and Ollama
- Read-only technical investigation tools
- Automated sandbox code repair and regression testing
- Versioned Product Requirements Documents (PRDs)
- Stakeholder conflict detection
- Authenticated human approval
- Automated engineering ticket generation
- Role-Based Access Control (RBAC)
- Issue ownership and blocker tracking
- Historical memory and audit logs
- Interactive Streamlit dashboard

## System Architecture

```mermaid
flowchart TD
    A[User] --> B[Streamlit Dashboard]
    B --> C[Authentication and RBAC]
    C --> D[AI Agent Orchestrator]
    D --> E[Groq]
    D --> F[Ollama]
    D --> G[Tool Registry]
    G --> H[Business Sandbox]
    G --> I[Engineering Agent]
    G --> J[Product Manager Agent]
    I --> K[Testing and Review]
    J --> L[Human Approval]
    L --> M[Engineering Tickets]
    D --> N[(SQLite Database)]
    N --> O[Historical Memory]
    N --> P[Evaluation Framework]
```

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | Streamlit |
| Backend | Python and FastAPI |
| Database | SQLite |
| Cloud LLM | Groq GPT-OSS 20B |
| Local LLM | Ollama Llama 3.1 8B |
| Validation | Pydantic |
| Testing | Pytest |
| Version Control | Git and GitHub |

## Evaluation Results

| Metric | Observed Result |
|---|---:|
| Automated Tests | 41/41 Passed |
| Mandatory Scenarios | 5/5 Passed |
| Demonstration Classification Accuracy | 100% |
| Recorded LLM Calls | 106 |
| Average Model Latency | 3.76 seconds |
| Maximum Model Latency | 30.07 seconds |
| Input Tokens | 274,596 |
| Output Tokens | 14,907 |
| PRD Versions | 3 |
| Generated Engineering Tickets | 13 |

## Mandatory Scenario Evaluation

| Scenario | Result |
|---|---|
| Incorrect collection dashboard | PASS |
| Vague AI productivity requirement | PASS |
| Intentional compliance restriction | PASS |
| Conflicting stakeholder requirements | PASS |
| Failed repair and escalation | PASS |

## Installation and Setup

Clone the repository:

```bash
git clone https://github.com/syadav94622-code/ResolveAI-Pro.git
cd ResolveAI-Pro
```

Create a virtual environment on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Configure the local environment using `.env.example`.

For local model inference, install Ollama and run:

```bash
ollama pull llama3.1:8b
```

Create the administrator account:

```bash
python governance_demo.py --bootstrap
```

Launch the application:

```powershell
powershell -ExecutionPolicy Bypass -File .\start_local.ps1
```

Open http://localhost:8501 in your browser.

## Running Tests

```bash
python -m pytest tests/ -q
```

## User Roles

- Administrator
- Product Manager
- Engineer
- Stakeholder

## Documentation

- [System Architecture](docs/ARCHITECTURE_AND_SETUP.md)
- [Decision Log](docs/DECISION_LOG.md)
- [Evaluation Results](docs/EVALUATION_RESULTS.md)
- [Evaluation Report](evaluation/report.json)
- [Scenario Results](evaluation/scenario_results.csv)

## Security and Human Oversight

- Salted PBKDF2 password hashing
- Expiring authentication sessions
- Backend role permission checks
- Structured tool validation
- Restricted sandbox repairs
- Human approval before ticket generation
- No automatic production deployment

## Limitations

The application is a local prototype using synthetic business data.

Evaluation results are retrospective measurements of selected demonstration scenarios, not an independent held-out benchmark.

Compliance reclassification uses a controlled backend workflow. Engineering repairs generate local review artifacts rather than automatically publishing GitHub pull requests.

Follow-up detection is scan-based. Production deployment and enterprise security hardening remain future improvements.

## Project Objective

Reduce manual investigation effort, improve engineering productivity, preserve organizational knowledge, and enable responsible AI-assisted product and engineering management.
