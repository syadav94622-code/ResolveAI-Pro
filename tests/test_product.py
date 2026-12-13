from core import governance as gov

import pytest

from core import database as db

from tools import product_tools as product

from tools.registry import get_tool_definitions


@pytest.fixture
def product_issue(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "product_test.db"
    )

    db.init_db()

    issue_id = db.create_issue(
        "Agent productivity",
        "Improve agent productivity using AI",
        "test_user"
    )

    db.update_classification(
        issue_id,
        "feature",
        "New product functionality"
    )

    product.prepare_product(issue_id)

    gov.bootstrap_admin(
        "test_admin", "TestPassword123!"
    )

    token = gov.login(
        "test_admin", "TestPassword123!"
    )

    gov.create_user(
        token,
        "product_owner",
        "TestPassword123!",
        "product_manager"
    )

    gov.logout(token)



    return issue_id


def payload(decision="Human review required"):

    return {
        "title": "AI Agent Assistant",
        "problem_statement": "Manual notes consume time",
        "target_users": ["Collection agents"],
        "business_objectives": ["Reduce manual work"],
        "proposed_solution": "AI-generated call summaries",
        "alternatives": ["Manual templates"],
        "requirements": [
            {
                "key": "summary_review",
                "decision": decision,
                "acceptance_criteria": [
                    "Summary is available after the call"
                ]
            }
        ],
        "success_metrics": [
            "Measure reduction in after-call work"
        ],
        "risks": ["Incorrect AI summaries"],
        "dependencies": ["Call transcripts"],
        "out_of_scope": ["Automatic customer calling"],
        "assumptions": ["Transcript access is authorised"]
    }


def test_prd_creation(product_issue):

    result = product.draft_prd(
        product_issue,
        **payload()
    )

    assert result["version"] == 1

    assert result["status"] == "prd_ready"

    assert len(
        product.get_versions(product_issue)
    ) == 1


def test_conflict_preserves_history(product_issue):

    product.draft_prd(
        product_issue,
        **payload()
    )

    result = product.draft_prd(
        product_issue,
        **payload("Automatic publication")
    )

    assert result["version"] == 2

    assert result["status"] == "stakeholder_review"

    assert len(result["conflicts"]) == 1

    versions = product.get_versions(product_issue)

    assert versions[0]["content"]["requirements"][0][
        "decision"
    ] == "Human review required"


def test_omitted_requirement_preserved(product_issue):

    product.draft_prd(
        product_issue,
        **payload()
    )

    revised = payload()

    revised["requirements"] = [{
        "key": "summary_latency",
        "decision": "Generate summaries promptly",
        "acceptance_criteria": [
            "Latency is measured"
        ]
    }]

    result = product.draft_prd(
        product_issue,
        **revised
    )

    keys = {
        item["key"]
        for item in result["content"]["requirements"]
    }

    assert keys == {
        "summary_review",
        "summary_latency"
    }


def test_human_approval_generates_tickets(product_issue):

    product.draft_prd(
        product_issue,
        **payload()
    )

    assert product.get_tickets(product_issue) == []

    result = approve_as_test_owner(
        product_issue,
        1,
        "product_owner"
    )

    assert result["status"] == "prd_approved"

    assert result["tickets_created"] == 1

    tickets = product.get_tickets(product_issue)

    assert len(tickets) == 1

    assert tickets[0]["prd_version"] == 1


def test_conflict_requires_resolution(product_issue):

    product.draft_prd(
        product_issue,
        **payload()
    )

    product.draft_prd(
        product_issue,
        **payload("Automatic publication")
    )

    with pytest.raises(PermissionError):

        approve_as_test_owner(
            product_issue,
            2,
            "product_owner"
        )

    assert product.get_tickets(product_issue) == []

    result = approve_as_test_owner(
        product_issue,
        2,
        "product_owner",
        "Explicitly approve the revised requirement"
    )

    assert result["status"] == "prd_approved"


def test_stale_prd_cannot_be_approved(product_issue):

    product.draft_prd(
        product_issue,
        **payload()
    )

    product.draft_prd(
        product_issue,
        **payload("Automatic publication")
    )

    with pytest.raises(PermissionError):

        approve_as_test_owner(
            product_issue,
            1,
            "product_owner"
        )


def test_ai_cannot_access_approval_tool(product_issue):

    names = {
        tool["name"]
        for tool in get_tool_definitions(product_issue)
    }

    assert "draft_prd" in names

    assert "get_product_context" in names

    assert "approve_prd" not in names


def approve_as_test_owner(
    issue_id, version, approved_by, resolution=""
):

    token = gov.login(
        approved_by, "TestPassword123!"
    )

    try:

        return product.approve_prd(
            issue_id,
            version,
            approved_by,
            resolution,
            session_token=token
        )

    finally:

        gov.logout(token)
