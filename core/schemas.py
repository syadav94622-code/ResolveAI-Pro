
from typing import Literal
from pydantic import BaseModel, ConfigDict


Classification = Literal[
    "bug",
    "feature",
    "enhancement",
    "operational",
    "duplicate",
    "unknown"
]


class StrictArguments(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True
    )


class EmptyArguments(StrictArguments):
    pass


class SearchArguments(StrictArguments):
    query: str


class ClassificationArguments(StrictArguments):
    classification: Classification
    reasoning: str
    evidence_ids: list[int]


class APIArguments(StrictArguments):
    endpoint: Literal[
        "/health",
        "/dashboard",
        "/collections",
        "/agents",
        "/dialer/config",
        "/policies"
    ]


class DatabaseArguments(StrictArguments):
    query_name: Literal[
        "transactions",
        "settled_total",
        "status_summary",
        "agents"
    ]


class SourceArguments(StrictArguments):
    filename: Literal[
        "collections.py",
        "dialer.py",
        "seed.py",
        "api.py"
    ]


class DialerArguments(StrictArguments):
    call_time: str


class QuestionArguments(StrictArguments):
    question: str


class ConclusionArguments(StrictArguments):
    summary: str

class PatchArguments(StrictArguments):

    old_expression: str
    new_expression: str
    reasoning: str


class ReviewArguments(StrictArguments):

    summary: str


class EscalationArguments(StrictArguments):

    reason: str
