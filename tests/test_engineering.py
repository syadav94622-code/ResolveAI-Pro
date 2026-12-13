import pytest

from core import database as db
from tools import engineering_tools as eng


@pytest.fixture
def bug_issue(tmp_path, monkeypatch):

    monkeypatch.setattr(
        db,
        "DB_PATH",
        tmp_path / "repair_test.db"
    )

    monkeypatch.setattr(
        eng,
        "WORKSPACE_ROOT",
        tmp_path / "workspaces"
    )

    monkeypatch.setattr(
        eng,
        "MAX_FIX_ATTEMPTS",
        2
    )

    db.init_db()

    issue_id = db.create_issue(
        "Collection bug",
        "Dashboard numbers are incorrect",
        "test_user"
    )

    db.update_classification(
        issue_id,
        "bug",
        "Incorrect collection calculation"
    )

    eng.prepare_workspace(issue_id)

    return issue_id


def test_workspace_creation(bug_issue):

    assert eng.workspace_exists(bug_issue)

    state = eng.load_state(bug_issue)

    assert state["attempts"] == 0
    assert state["review_created"] is False


def test_reject_unsafe_patch(bug_issue):

    with pytest.raises(PermissionError):

        eng.apply_patch(
            bug_issue,
            'transaction["status"] != "FAILED"',
            'open(".env").read()',
            "Unsafe modification"
        )


def test_review_requires_passing_tests(bug_issue):

    with pytest.raises(PermissionError):

        eng.create_review_request(
            bug_issue,
            "Unverified repair"
        )


def test_patch_and_validate(bug_issue):

    original_path = (
        eng.BASE_DIR / "sandbox" / "collections.py"
    )

    original = original_path.read_bytes()

    result = eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "SUCCESS"',
        "Exclude unsettled transactions"
    )

    assert result["applied"] is True

    tests = eng.run_repair_tests(bug_issue)

    assert tests["passed"] is True, tests["output"]

    review = eng.create_review_request(
        bug_issue,
        "Collection bug repaired"
    )

    assert review["status"] == "awaiting_review"

    assert original_path.read_bytes() == original

    assert (
        eng.workspace_path(bug_issue)
        / "review_request.json"
    ).exists()


def test_failed_repair_escalation(bug_issue):

    eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "PENDING"',
        "Incorrect candidate patch"
    )

    tests = eng.run_repair_tests(bug_issue)

    assert tests["passed"] is False

    with pytest.raises(PermissionError):

        eng.create_review_request(
            bug_issue,
            "Failed patch"
        )

    result = eng.escalate_repair(
        bug_issue,
        "Candidate failed regression tests"
    )

    assert result["status"] == "escalated"

    assert (
        eng.workspace_path(bug_issue)
        / "escalation.json"
    ).exists()


def test_fix_attempt_limit(bug_issue, monkeypatch):

    monkeypatch.setattr(
        eng,
        "MAX_FIX_ATTEMPTS",
        1
    )

    eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "PENDING"',
        "First candidate"
    )

    eng.run_repair_tests(bug_issue)

    with pytest.raises(RuntimeError):

        eng.apply_patch(
            bug_issue,
            'transaction["status"] == "PENDING"',
            'transaction["status"] == "SUCCESS"',
            "Second candidate"
        )


def test_automatic_repair_completion(bug_issue):

    eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "SUCCESS"',
        "Include only settled transactions"
    )

    result = eng.advance_repair(bug_issue)

    assert result["stop"] is True

    assert result["status"] == "awaiting_review"

    state = eng.load_state(bug_issue)

    assert state["latest_tests"]["passed"] is True
    assert state["review_created"] is True


def test_automatic_escalation(bug_issue, monkeypatch):

    monkeypatch.setattr(
        eng,
        "MAX_FIX_ATTEMPTS",
        1
    )

    eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "PENDING"',
        "Incorrect candidate"
    )

    result = eng.advance_repair(bug_issue)

    assert result["stop"] is True

    assert result["status"] == "escalated"

    state = eng.load_state(bug_issue)

    assert state["escalated"] is True
    assert state["review_created"] is False


def test_prevent_untested_second_patch(bug_issue):

    eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "PENDING"',
        "First candidate"
    )

    with pytest.raises(PermissionError):

        eng.apply_patch(
            bug_issue,
            'transaction["status"] == "PENDING"',
            'transaction["status"] == "SUCCESS"',
            "Untested second candidate"
        )


def test_prevent_changing_passing_patch(bug_issue):

    eng.apply_patch(
        bug_issue,
        'transaction["status"] != "FAILED"',
        'transaction["status"] == "SUCCESS"',
        "Correct candidate"
    )

    tests = eng.run_repair_tests(bug_issue)

    assert tests["passed"] is True

    with pytest.raises(PermissionError):

        eng.apply_patch(
            bug_issue,
            'transaction["status"] == "SUCCESS"',
            'transaction["status"] == "PENDING"',
            "Unnecessary modification"
        )
