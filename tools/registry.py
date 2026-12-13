
from core import database as db

from core.schemas import (
    EmptyArguments,
    SearchArguments,
    ClassificationArguments,
    APIArguments,
    DatabaseArguments,
    SourceArguments,
    DialerArguments,
    QuestionArguments,
    ConclusionArguments
)

from tools.investigation_tools import (
    call_api,
    query_database,
    read_source_code,
    read_logs,
    check_dialer
)

from tools.knowledge_tools import (
    search_knowledge,
    find_duplicates
)


def update_classification(
    issue_id,
    classification,
    reasoning,
    evidence_ids
):

    available_ids = {
        item["id"]
        for item in db.get_evidence(issue_id)
    }

    if not set(evidence_ids).issubset(available_ids):

        raise ValueError(
            "Classification references unknown evidence"
        )

    explanation = (
        f"{reasoning}\n"
        f"Evidence IDs: {evidence_ids}"
    )

    db.update_classification(
        issue_id,
        classification,
        explanation
    )

    return {
        "classification": classification,
        "reasoning": reasoning,
        "evidence_ids": evidence_ids
    }


def finish_analysis(issue_id, summary):

    issue = db.get_issue(issue_id)

    if issue is None:
        raise ValueError("Issue not found")

    if issue["classification"] == "unknown":
        raise ValueError(
            "Classification has not been persisted. "
            "Use update_classification before "
            "finishing the analysis."
        )

    return {
        "stop": True,
        "status": "analysis_ready",
        "reply": summary
    }


def build_registry(issue_id):

    return {

        "search_knowledge": (
            "Search organisation policies and knowledge.",
            SearchArguments,
            search_knowledge
        ),

        "find_duplicates": (
            "Find potentially related historical issues.",
            SearchArguments,
            lambda query: find_duplicates(issue_id, query)
        ),

        "call_api": (
            "Inspect an authorised sandbox API endpoint.",
            APIArguments,
            call_api
        ),

        "query_database": (
            "Retrieve actual read-only business records.",
            DatabaseArguments,
            query_database
        ),

        "read_source_code": (
            "Read an authorised application source file.",
            SourceArguments,
            read_source_code
        ),

        "read_logs": (
            "Read recent real application logs.",
            EmptyArguments,
            read_logs
        ),

        "check_dialer": (
            "Check calling permissions at a local time.",
            DialerArguments,
            check_dialer
        ),

        "update_classification": (
            "Record or revise the issue classification.",
            ClassificationArguments,
            lambda **args: update_classification(
                issue_id, **args
            )
        ),

        "ask_user": (
            "Pause and request genuinely missing information.",
            QuestionArguments,
            lambda question: {
                "stop": True,
                "status": "gathering_context",
                "reply": question
            }
        ),

        "finish_analysis": (
            "Conclude analysis after persisting classification.",
            ConclusionArguments,
            lambda summary: finish_analysis(
                issue_id, summary
            )
        )
    }


def get_tool_definitions(issue_id):

    definitions = []

    for name, entry in build_registry(issue_id).items():

        description, schema, function = entry

        definitions.append({
            "type": "function",
            "name": name,
            "description": description,
            "parameters": schema.model_json_schema(),
            "strict": True
        })

    return definitions


def execute_tool(issue_id, name, arguments):

    registry = build_registry(issue_id)

    if name not in registry:
        raise PermissionError("Unknown tool requested")

    description, schema, function = registry[name]

    validated = schema.model_validate(arguments)

    return function(**validated.model_dump())
