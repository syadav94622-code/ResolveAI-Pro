
import json
import pytest

from types import SimpleNamespace
from core import database as db
from core import agent
from tools.registry import execute_tool

from tools.investigation_tools import (
    read_source_code,
    query_database
)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "test_agent.db"
    )

    db.init_db()


def create_test_issue():

    return db.create_issue(
        "Test dashboard",
        "Collection amount is incorrect",
        "test_user"
    )


def test_source_permission():

    with pytest.raises(PermissionError):

        read_source_code("../.env")


def test_sql_permission():

    with pytest.raises(PermissionError):

        query_database(
            "DROP TABLE transactions"
        )


def test_unknown_tool():

    issue_id = create_test_issue()

    with pytest.raises(PermissionError):

        execute_tool(
            issue_id,
            "execute_shell",
            {"command": "whoami"}
        )


def test_classification_tool():

    issue_id = create_test_issue()

    execute_tool(
        issue_id,
        "update_classification",
        {
            "classification": "bug",
            "reasoning": "Provisional suspected defect",
            "evidence_ids": []
        }
    )

    assert db.get_issue(
        issue_id
    )["classification"] == "bug"


def fake_response(name, args, call_id):

    return SimpleNamespace(
        output=[
            SimpleNamespace(
                type="function_call",
                name=name,
                arguments=json.dumps(args),
                call_id=call_id
            )
        ],
        output_text="",
        usage=None
    )


def test_agent_execution(monkeypatch):

    issue_id = create_test_issue()

    responses = iter([

        fake_response(
            "update_classification",
            {
                "classification": "bug",
                "reasoning": "Suspected defect",
                "evidence_ids": []
            },
            "call_1"
        ),

        fake_response(
            "ask_user",
            {
                "question": "What amount was expected?"
            },
            "call_2"
        )
    ])

    monkeypatch.setattr(
        agent,
        "generate_response",
        lambda *args, **kwargs: next(responses)
    )

    result = agent.run_agent(
        issue_id,
        client=object()
    )

    assert result["status"] == "gathering_context"

    assert db.get_issue(
        issue_id
    )["classification"] == "bug"

    assert len(db.get_evidence(issue_id)) == 2


def test_agent_failure_recovery(monkeypatch):

    issue_id = create_test_issue()

    def failing_model(*args, **kwargs):

        raise TimeoutError("API unavailable")

    monkeypatch.setattr(
        agent,
        "generate_response",
        failing_model
    )

    result = agent.run_agent(
        issue_id,
        client=object()
    )

    assert result["status"] == "blocked"

    assert db.get_issue(issue_id) is not None

    assert any(
        log["action"] == "agent_error"
        for log in db.get_audit_logs(issue_id)
    )


def test_finish_requires_classification():

    issue_id = create_test_issue()

    with pytest.raises(ValueError):

        execute_tool(
            issue_id,
            "finish_analysis",
            {
                "summary": "Investigation completed"
            }
        )


def test_unstructured_response_recovery(monkeypatch):

    issue_id = create_test_issue()

    responses = iter([

        SimpleNamespace(
            output=[],
            output_text="Classification: bug",
            usage=None
        ),

        fake_response(
            "update_classification",
            {
                "classification": "bug",
                "reasoning": "Suspected defect",
                "evidence_ids": []
            },
            "call_recovery_1"
        ),

        fake_response(
            "finish_analysis",
            {
                "summary": "Analysis completed"
            },
            "call_recovery_2"
        )
    ])

    monkeypatch.setattr(
        agent,
        "generate_response",
        lambda *args, **kwargs: next(responses)
    )

    result = agent.run_agent(
        issue_id,
        client=object()
    )

    assert result["status"] == "analysis_ready"

    assert db.get_issue(
        issue_id
    )["classification"] == "bug"

    assert any(
        log["action"] == "unstructured_response_detected"
        for log in db.get_audit_logs(issue_id)
    )

