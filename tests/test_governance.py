import pytest

from datetime import datetime, timedelta, timezone

from core import database as db
from core import governance as gov

from tools import product_tools as product
from tools import investigation_tools


@pytest.fixture
def setup(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db, "DB_PATH", tmp_path / "governance.db"
    )

    db.init_db()

    password = "TestPassword123!"

    gov.bootstrap_admin("admin", password)

    admin = gov.login("admin", password)

    for username, role in [
        ("owner", "product_manager"),
        ("engineer", "engineer"),
        ("requester", "stakeholder")
    ]:

        gov.create_user(
            admin, username, password, role
        )

    issue = db.create_issue(
        "Test issue",
        "Controlled evaluation",
        "requester"
    )

    return {
        "issue": issue,
        "admin": admin,
        "owner": gov.login("owner", password),
        "engineer": gov.login("engineer", password),
        "requester": gov.login("requester", password)
    }


def test_password_not_stored_plaintext(setup):

    with db.get_connection() as conn:

        user = conn.execute("""
            SELECT * FROM governance_users
            WHERE username = 'admin'
        """).fetchone()

    assert user["password_hash"] != "TestPassword123!"


def test_invalid_credentials(setup):

    with pytest.raises(PermissionError):

        gov.login("admin", "wrong-password")


def test_logout_revokes_session(setup):

    gov.logout(setup["engineer"])

    with pytest.raises(PermissionError):

        gov.get_actor(setup["engineer"])


def test_role_permission(setup):

    with pytest.raises(PermissionError):

        gov.require_permission(
            setup["engineer"],
            "approve_prd"
        )


def test_unauthenticated_prd_approval(setup):

    with pytest.raises(PermissionError):

        product.approve_prd(
            setup["issue"], 1, "owner"
        )


def test_stakeholder_access_scope(setup):

    other = db.create_issue(
        "Private issue",
        "Other stakeholder issue",
        "someone_else"
    )

    assert gov.view_issue(
        setup["requester"],
        setup["issue"]
    )

    with pytest.raises(PermissionError):

        gov.view_issue(
            setup["requester"],
            other
        )


def test_assign_owner(setup):

    result = gov.assign_issue(
        setup["admin"],
        setup["issue"],
        "engineer"
    )

    assert result["owner"] == "engineer"

    with pytest.raises(PermissionError):

        gov.assign_issue(
            setup["requester"],
            setup["issue"],
            "owner"
        )


def test_followup_deduplication(setup):

    gov.change_status(
        setup["issue"],
        "awaiting_review"
    )

    future = (
        datetime.now(timezone.utc)
        + timedelta(days=2)
    )

    first = gov.scan_followups(
        setup["admin"], future
    )

    second = gov.scan_followups(
        setup["admin"], future
    )

    assert len(first) == len(second) == 1
    assert first[0]["overdue"] is True


def test_close_and_reopen(setup):

    issue = setup["issue"]

    db.update_classification(
        issue, "operational", "Verified policy"
    )

    gov.change_status(issue, "analysis_ready")

    gov.assign_issue(
        setup["admin"], issue, "engineer"
    )

    gov.set_blocker(
        setup["engineer"], issue,
        "Waiting for verification"
    )

    with pytest.raises(PermissionError):

        gov.validate_and_close(
            setup["engineer"],
            issue,
            "Human verified intended behaviour."
        )

    gov.set_blocker(
        setup["engineer"], issue, ""
    )

    closed = gov.validate_and_close(
        setup["engineer"],
        issue,
        "Human verified intended behaviour."
    )

    assert closed["status"] == "resolved"

    result = gov.reopen_issue(
        setup["requester"],
        issue,
        "New contradictory evidence received"
    )

    assert result["status"] == "reopened"


def test_compliance_revision_and_memory(
    setup, monkeypatch
):

    issue = setup["issue"]

    db.update_classification(
        issue, "bug", "Provisional hypothesis"
    )

    monkeypatch.setattr(
        investigation_tools,
        "call_api",
        lambda endpoint: {
            "policy_id": "CALL-001",
            "cutoff": "19:00"
        }
    )

    monkeypatch.setattr(
        investigation_tools,
        "check_dialer",
        lambda call_time: {
            "allowed": call_time < "19:00",
            "policy_id": "CALL-001"
        }
    )

    result = gov.investigate_call_policy(
        setup["engineer"], issue
    )

    assert result["classification"] == "operational"

    assert db.get_issue(
        issue
    )["classification"] == "operational"

    gov.publish_lesson(
        setup["engineer"],
        issue,
        "CALL-001",
        "Evening calls blocked by compliance policy",
        result["evidence_ids"]
    )

    lessons = gov.search_lessons(
        "evening calls compliance"
    )

    assert len(lessons) == 1

    assert lessons[0]["issue_id"] == issue
