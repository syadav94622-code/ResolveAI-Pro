# ResolveAI Pro

### Autonomous AI Product & Engineering Agent

ResolveAI Pro is a hybrid AI platform that investigates
business issues, proposes controlled software repairs,
generates product requirements and maintains human oversight.

## Key Features

- Intelligent issue classification and investigation
- Hybrid Groq and Ollama LLM architecture
- Autonomous sandbox repair and automated testing
- Versioned PRDs and stakeholder conflict detection
- Human approval and engineering ticket generation
- Authentication and role-based access control
- Issue ownership, blockers and follow-up tracking
- Verified historical memory and audit logs
- Interactive Streamlit dashboard

## Technology Stack

Python, Streamlit, FastAPI, SQLite, Pydantic,
Groq, Ollama, Pytest and Git.

## Evaluation Results

| Metric | Result |
|---|---:|
| Automated tests | 41/41 passed |
| Mandatory demonstration scenarios | 5/5 passed |
| Demonstration classification accuracy | 100% |
| Recorded LLM calls | 106 |
| Mean model-call latency | 3.76 seconds |
| Generated engineering tickets | 13 |

## Installation

1. Clone this repository.
2. Create and activate a Python virtual environment.
3. Install dependencies:

       pip install -r requirements.txt

4. Configure the local .env file using .env.example.
5. Configure Groq credentials or the local Ollama model.
6. Create an administrator:

       python governance_demo.py --bootstrap

7. Launch the application on Windows:

       powershell -ExecutionPolicy Bypass -File .\start_local.ps1

8. Open http://localhost:8501.

## Testing

    python -m pytest tests/ -q

## Documentation

- [System Architecture](docs/ARCHITECTURE_AND_SETUP.md)
- [Decision Log](docs/DECISION_LOG.md)
- [Evaluation Results](docs/EVALUATION_RESULTS.md)
- [Measured Evaluation Report](evaluation/report.json)

## Limitations

This is a local demonstration prototype using synthetic
business data. Evaluation results are retrospective and
are not an independent held-out benchmark.

A fresh installation requires new demonstration records
before the retrospective evaluation can be rerun.

Repairs generate local review artifacts. Production
deployment, continuous scheduling and enterprise security
hardening remain future work.
