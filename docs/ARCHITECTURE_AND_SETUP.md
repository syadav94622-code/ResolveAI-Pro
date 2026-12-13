# ResolveAI Pro - System Architecture

## 1. Overview

ResolveAI Pro is a hybrid AI product and engineering
agent designed to investigate business issues,
propose restricted software repairs, generate
versioned product requirements, and maintain
human oversight.

## 2. Architecture

```mermaid
flowchart TD
    U[Authenticated User] --> UI[Streamlit Application]
    UI --> G[Authentication and Governance]
    G --> A[Agent Orchestrator]
    A --> L[LLM Provider Router]
    L --> C[Groq Cloud Model]
    L --> O[Ollama Local Model]
    A --> T[Validated Tool Registry]
    T --> I[Technical Investigation]
    T --> E[Engineering Workspace]
    T --> P[Product Management]
    T --> K[Historical Knowledge]
    I --> S[FastAPI Business Sandbox]
    E --> R[Tests and Local Review Request]
    P --> H[Human Approval]
    H --> J[Engineering Tickets]
    A --> D[(SQLite Database)]
    G --> D
    P --> D
    K --> D
    D --> V[Evaluation Framework]
```

## 3. Major Components

| Component | Responsibility |
|---|---|
| Streamlit UI | Authenticated user workspace |
| Agent orchestrator | Bounded AI reasoning and tool execution |
| LLM provider router | Cloud inference and local fallback |
| Tool registry | Structured validation and tool access |
| Investigation tools | Read-only API, database and source inspection |
| Engineering workspace | Restricted patches and isolated project copies |
| Product manager | PRDs, conflicts, approvals and tickets |
| Governance | Authentication, role permissions and ownership |
| SQLite | Persistent issues, evidence and audit history |
| Knowledge base | Verified historical lessons |
| Evaluation | Retrospective scenario verification |

## 4. Engineering Workflow

Issue submission -> Context gathering -> Classification
-> Evidence collection -> Workspace preparation
-> Restricted patch -> Automated tests
-> Local review request or escalation.

No automatic production deployment or merge occurs.

## 5. Product Workflow

Stakeholder request -> Requirement gathering
-> Structured PRD generation -> Version comparison
-> Conflict detection -> Authenticated human approval
-> Engineering ticket generation.

## 6. Security Decisions

- Passwords are hashed using salted PBKDF2.
- Login sessions expire and can be revoked.
- Governance operations enforce role permissions.
- Tool arguments are validated before execution.
- Engineering changes are restricted to allowlisted files
  and supported patch expressions.
- Production writes are disabled in the demonstration.
- API keys and local database files are excluded from Git.
- Only synthetic business data should be used.

## 7. Limitations

- SQLite is appropriate for the local prototype,
  not a highly concurrent enterprise deployment.
- Legacy development scripts require trusted local access.
- Engineering workspace isolation is not an OS security sandbox.
- Review requests are currently local artifacts.
- Follow-up generation currently requires a scan.
- PRD conflict detection depends on stable requirement keys.
- Classification results are based on selected demonstrations.
- Compliance reclassification uses a controlled backend workflow.
- Production security hardening remains necessary.
- Complete frontend end-to-end verification is pending.
