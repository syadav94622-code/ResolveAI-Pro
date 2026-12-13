from core.governance import search_lessons

from tools.product_tools import get_product_tools, product_enabled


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
    ConclusionArguments,
    PatchArguments,
    ReviewArguments,
    EscalationArguments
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

from tools.engineering_tools import (
    workspace_exists,
    inspect_repair,
    apply_patch,
    run_repair_tests,
    create_review_request,
    escalate_repair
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

    if (
        issue["classification"] in {"feature", "enhancement"}
        and product_enabled(issue_id)
    ):
        raise PermissionError(
            "Product workflow active. Use draft_prd "
            "or ask_user instead."
        )

    if issue["classification"] == "unknown":
        raise ValueError(
            "Persist classification before completion"
        )

    if (
        issue["classification"] == "bug"
        and workspace_exists(issue_id)
    ):
        raise ValueError(
            "Repair mode is active. Use repair tools "
            "and submit a review or escalate."
        )

    return {
        "stop": True,
        "status": "analysis_ready",
        "reply": summary
    }


def build_registry(issue_id):

    registry = {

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
            "Read original application source code.",
            SourceArguments,
            read_source_code
        ),

        "read_logs": (
            "Read actual application logs.",
            EmptyArguments,
            read_logs
        ),

        "check_dialer": (
            "Check calling permissions.",
            DialerArguments,
            check_dialer
        ),

        "update_classification": (
            "Record or revise classification.",
            ClassificationArguments,
            lambda **args: update_classification(
                issue_id, **args
            )
        ),

        "ask_user": (
            "Request genuinely missing information.",
            QuestionArguments,
            lambda question: {
                "stop": True,
                "status": "gathering_context",
                "reply": question
            }
        ),

        "finish_analysis": (
            "Conclude investigation after classification.",
            ConclusionArguments,
            lambda summary: finish_analysis(
                issue_id, summary
            )
        )
    }

    issue = db.get_issue(issue_id)

    if (
        issue
        and issue["classification"] == "bug"
        and workspace_exists(issue_id)
    ):

        registry.update({

            "inspect_repair": (
                "Inspect current repair workspace code, "
                "patch diff, test results and attempts.",
                EmptyArguments,
                lambda: inspect_repair(issue_id)
            ),

            "apply_patch": (
                "Replace exactly one transaction status "
                "comparison in the repair workspace. "
                "Provide old expression, new expression "
                "and evidence-based reasoning.",
                PatchArguments,
                lambda **args: apply_patch(
                    issue_id, **args
                )
            ),

            "run_repair_tests": (
                "Run actual regression tests against "
                "the current repair workspace.",
                EmptyArguments,
                lambda: run_repair_tests(issue_id)
            ),

            "create_review_request": (
                "Create a local human-review request "
                "after a patch passes all tests.",
                ReviewArguments,
                lambda summary: create_review_request(
                    issue_id, summary
                )
            ),

            "escalate_repair": (
                "Escalate unsuccessful repair with "
                "test failures and investigation evidence.",
                EscalationArguments,
                lambda reason: escalate_repair(
                    issue_id, reason
                )
            )
        })

    registry.update(get_product_tools(issue_id))

    registry["search_verified_memory"] = (
        "Search verified shared lessons from previous "
        "investigations and human corrections.",
        SearchArguments,
        search_lessons
    )

    return registry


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
