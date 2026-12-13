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
Automated tests must not modify real issue data.