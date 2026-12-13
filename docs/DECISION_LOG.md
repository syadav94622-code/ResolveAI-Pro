# ResolveAI Architecture Decision Log

## Decision 001: Python as primary language

Reason:
Fast development and strong AI ecosystem.

## Decision 002: SQLite for persistent storage

Alternative: PostgreSQL

Reason:
SQLite reduces deployment complexity for the MVP.

Trade-off:
Limited concurrent write scalability.

## Decision 003: Preserve classification history

Alternative: Overwrite previous classifications.

Reason:
The agent must support reclassification,
accountability and auditable decisions.

## Decision 004: Isolated test database

Reason:
Automated tests must not modify real issue data.## Decision 005: Separate Business Sandbox

Alternative: Connect to real production systems.

Reason:
A sandbox provides reproducible and authorised
investigation without risking production data.

## Decision 006: Separate Business Database

Reason:
Separate application data from agent memory.

## Decision 007: Reproducible Collection Bug

Reason:
Demonstrate actual root cause investigation,
code patching and regression testing.

## Decision 008: Policy-Driven Dialer

Reason:
Demonstrate that reported problems are not
always software defects.

## Decision 009: Real Automated Tests

Reason:
The agent must validate fixes using executable
tests rather than relying on LLM assertions.
## Decision: Dual LLM Provider Architecture

Primary Provider:
Groq with GPT-OSS 20B.

Fallback Provider:
Ollama with Llama 3.1 8B.

Rejected Approach:
Paid OpenAI-only integration.

Reason:
API credits were unavailable. Groq offers
limited free-tier inference, while Ollama
provides local inference without API charges.

Benefits:
- Reduced provider dependency.
- Improved failure recovery.
- Cost-aware inference.
- Common tool-calling interface.

Trade-offs:
- Different reasoning quality between models.
- Local inference depends on hardware.
- Cloud API quotas may interrupt execution.
- Cloud inference requires authorised data sharing.
## Phase 5: Autonomous Product Management

Implemented:
- Contextual stakeholder requirement gathering.
- Structured LLM-based PRD generation.
- Pydantic schema validation.
- Persistent PRD version history.
- Stable requirement identifiers.
- Stakeholder conflict detection.
- Explicit human approval gate.
- Engineering ticket generation after approval.

Verified Results:
- 31 automated tests passed.
- Three PRD versions created.
- Conflicting stakeholder requirements detected.
- Approval without conflict resolution rejected.
- Zero tickets before approval.
- 13 engineering tickets generated after approval.
- Mandatory human review retained.

Limitations:
- Conflict detection relies on stable requirement keys.
- Human approval is currently CLI-based.
- Engineering tickets are stored locally.
- Product success metrics are proposed targets,
  not measured production outcomes.
- External AI providers must not receive real customer
  data under the approved product privacy requirements.

