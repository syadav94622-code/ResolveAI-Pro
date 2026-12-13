
import pytest

from core import database as db


@pytest.fixture(autouse=True)
def test_database(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "test.db"
    )

    db.init_db()


def test_create_issue():

    issue_id = db.create_issue(
        "Dashboard issue",
        "Collection numbers are incorrect",
        "demo_user"
    )

    issue = db.get_issue(issue_id)

    assert issue is not None
    assert issue["status"] == "new"
    assert issue["classification"] == "unknown"


def test_conversation_memory():

    issue_id = db.create_issue(
        "Dashboard issue",
        "Numbers are incorrect",
        "demo_user"
    )

    db.add_message(
        issue_id,
        "assistant",
        "What is the expected amount?"
    )

    db.add_message(
        issue_id,
        "user",
        "1000 rupees"
    )

    messages = db.get_messages(issue_id)

    assert len(messages) == 3
    assert messages[-1]["content"] == "1000 rupees"


def test_classification_revision():

    issue_id = db.create_issue(
        "Dialer issue",
        "Unable to call after 7 PM",
        "demo_user"
    )

    db.update_classification(
        issue_id,
        "bug",
        "Initial suspected malfunction"
    )

    db.update_classification(
        issue_id,
        "operational",
        "Active calling policy prohibits calls"
    )

    issue = db.get_issue(issue_id)
    decisions = db.get_decisions(issue_id)

    assert issue["classification"] == "operational"
    assert len(decisions) == 2
    assert decisions[1]["old_classification"] == "bug"


def test_evidence_storage():

    issue_id = db.create_issue(
        "Collection mismatch",
        "Incorrect dashboard total",
        "demo_user"
    )

    db.add_evidence(
        issue_id,
        "database",
        {"expected": 1000, "actual": 1300}
    )

    evidence = db.get_evidence(issue_id)

    assert len(evidence) == 1
    assert evidence[0]["source"] == "database"


def test_audit_log():

    issue_id = db.create_issue(
        "Test issue",
        "Audit verification",
        "demo_user"
    )

    db.add_audit_log(
        issue_id,
        "AI",
        "investigation_started"
    )

    logs = db.get_audit_logs(issue_id)

    assert len(logs) == 2
    assert logs[-1]["action"] == "investigation_started"


def test_invalid_classification():

    issue_id = db.create_issue(
        "Test issue",
        "Invalid classification check",
        "demo_user"
    )

    with pytest.raises(ValueError):
        db.update_classification(
            issue_id,
            "invalid_type",
            "Invalid decision"
        )
