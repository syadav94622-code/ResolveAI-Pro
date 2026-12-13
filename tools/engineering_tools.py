
import os
import ast
import re
import sys
import json
import shutil
import hashlib
import difflib
import subprocess

from pathlib import Path

from core import database as db


BASE_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = BASE_DIR / "workspaces"

MAX_FIX_ATTEMPTS = int(
    os.getenv("MAX_FIX_ATTEMPTS", "2")
)

SANDBOX_FILES = [
    "__init__.py",
    "collections.py",
    "dialer.py",
    "seed.py",
    "api.py",
    "policies.json",
    "tests/__init__.py",
    "tests/test_collections.py",
    "tests/test_dialer.py",
    "tests/test_api.py"
]


def workspace_path(issue_id):

    if not re.fullmatch(
        r"ISS-[A-F0-9]+", issue_id
    ):
        raise ValueError("Invalid issue ID")

    return WORKSPACE_ROOT / issue_id


def require_bug(issue_id):

    issue = db.get_issue(issue_id)

    if issue is None:
        raise ValueError("Issue not found")

    if issue["classification"] != "bug":
        raise PermissionError(
            "Repair requires a bug classification"
        )

    return issue


def workspace_exists(issue_id):

    return (
        workspace_path(issue_id) / "state.json"
    ).is_file()


def save_state(issue_id, state):

    path = workspace_path(issue_id) / "state.json"

    temporary = path.with_suffix(".tmp")

    temporary.write_text(
        json.dumps(state, indent=2),
        encoding="utf-8"
    )

    temporary.replace(path)


def load_state(issue_id):

    path = workspace_path(issue_id) / "state.json"

    if not path.exists():
        raise RuntimeError("Repair workspace not prepared")

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def source_path(issue_id):

    return (
        workspace_path(issue_id)
        / "sandbox"
        / "collections.py"
    )


def source_hash(issue_id):

    return hashlib.sha256(
        source_path(issue_id).read_bytes()
    ).hexdigest()


def prepare_workspace(issue_id, force_failure=False):

    require_bug(issue_id)

    workspace = workspace_path(issue_id)

    if workspace_exists(issue_id):
        return inspect_repair(issue_id)

    workspace.mkdir(
        parents=True,
        exist_ok=True
    )

    for filename in SANDBOX_FILES:

        source = BASE_DIR / "sandbox" / filename

        target = workspace / "sandbox" / filename

        target.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        shutil.copy2(source, target)

    shutil.copy2(
        source_path(issue_id),
        workspace / "original_collections.txt"
    )

    if force_failure:

        test_file = (
            workspace / "sandbox" / "tests"
            / "test_external_dependency.py"
        )

        test_file.write_text(
            "from pathlib import Path\n\n"
            "def test_reconciliation_dependency():\n"
            "    dependency = Path('reconciliation.ready')\n"
            "    assert dependency.exists(), "
            "'External reconciliation dependency unavailable'\n",
            encoding="utf-8"
        )

    state = {
        "attempts": 0,
        "force_failure": force_failure,
        "latest_tests": None,
        "review_created": False,
        "escalated": False
    }

    save_state(issue_id, state)

    db.add_audit_log(
        issue_id,
        "human",
        "repair_workspace_prepared",
        str(workspace)
    )

    return inspect_repair(issue_id)


def get_diff(issue_id):

    workspace = workspace_path(issue_id)

    original = (
        workspace / "original_collections.txt"
    ).read_text(encoding="utf-8")

    modified = source_path(issue_id).read_text(
        encoding="utf-8"
    )

    return "".join(
        difflib.unified_diff(
            original.splitlines(keepends=True),
            modified.splitlines(keepends=True),
            fromfile="a/sandbox/collections.py",
            tofile="b/sandbox/collections.py"
        )
    )


def inspect_repair(issue_id):

    require_bug(issue_id)

    state = load_state(issue_id)

    return {
        "filename": "collections.py",
        "code": source_path(issue_id).read_text(
            encoding="utf-8"
        ),
        "attempts": state["attempts"],
        "max_attempts": MAX_FIX_ATTEMPTS,
        "latest_tests": state["latest_tests"],
        "diff": get_diff(issue_id),
        "review_created": state["review_created"],
        "escalated": state["escalated"]
    }


def validate_expression(expression):

    if len(expression) > 200:
        raise ValueError("Expression too long")

    if "\n" in expression:
        raise PermissionError(
            "Multiline patches are prohibited"
        )

    node = ast.parse(
        expression,
        mode="eval"
    ).body

    if not isinstance(node, ast.Compare):
        raise PermissionError(
            "Only status comparisons are permitted"
        )

    if len(node.ops) != 1:
        raise PermissionError(
            "Only one comparison is permitted"
        )

    if not isinstance(
        node.ops[0], (ast.Eq, ast.NotEq)
    ):
        raise PermissionError(
            "Unsupported comparison operator"
        )

    left = node.left

    if not isinstance(left, ast.Subscript):
        raise PermissionError("Invalid comparison field")

    if not (
        isinstance(left.value, ast.Name)
        and left.value.id == "transaction"
        and isinstance(left.slice, ast.Constant)
        and left.slice.value == "status"
    ):
        raise PermissionError(
            "Only transaction status can be modified"
        )

    right = node.comparators[0]

    if not (
        isinstance(right, ast.Constant)
        and right.value in (
            "SUCCESS", "PENDING", "FAILED"
        )
    ):
        raise PermissionError(
            "Unsupported transaction status"
        )

    return node


def ensure_repair_open(state):

    if state["review_created"]:
        raise PermissionError(
            "Repair already submitted for review"
        )

    if state["escalated"]:
        raise PermissionError(
            "Repair has already been escalated"
        )


def apply_patch(
    issue_id,
    old_expression,
    new_expression,
    reasoning
):

    require_bug(issue_id)

    state = load_state(issue_id)

    ensure_repair_open(state)

    if state["attempts"] >= MAX_FIX_ATTEMPTS:
        raise RuntimeError("Maximum fix attempts reached")

    # Mandatory patch safety checks

    latest_tests = state["latest_tests"]

    if state["attempts"] > 0:

        if latest_tests is None:
            raise PermissionError(
                "Validate the previous patch before "
                "applying another patch."
            )

        if (
            latest_tests.get("source_hash")
            != source_hash(issue_id)
        ):
            raise PermissionError(
                "Current patch must be tested first."
            )

        if latest_tests["passed"]:
            raise PermissionError(
                "Current patch already passes tests. "
                "Submit it for human review."
            )

    old_node = validate_expression(old_expression)

    new_node = validate_expression(new_expression)

    if ast.dump(old_node) == ast.dump(new_node):
        raise ValueError("Patch does not change behaviour")

    path = source_path(issue_id)

    original = path.read_text(encoding="utf-8")

    tree = ast.parse(original)

    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Compare)
        and ast.dump(node) == ast.dump(old_node)
        and ast.get_source_segment(
            original, node
        ) == old_expression
    ]

    if len(matches) != 1:
        raise ValueError(
            "Original expression must match exactly once"
        )

    if original.count(old_expression) != 1:
        raise ValueError(
            "Expression is not uniquely identifiable"
        )

    modified = original.replace(
        old_expression,
        new_expression,
        1
    )

    ast.parse(modified)

    path.write_text(
        modified,
        encoding="utf-8"
    )

    state["attempts"] += 1
    state["latest_tests"] = None

    save_state(issue_id, state)

    with db.get_connection() as conn:

        conn.execute("""
            UPDATE issues
            SET fix_attempts = ?, updated_at = ?
            WHERE id = ?
        """, (
            state["attempts"],
            db.timestamp(),
            issue_id
        ))

    db.add_audit_log(
        issue_id,
        "AI",
        "patch_applied",
        reasoning
    )

    return {
        "applied": True,
        "attempt": state["attempts"],
        "reasoning": reasoning,
        "diff": get_diff(issue_id)
    }


def run_repair_tests(issue_id):

    require_bug(issue_id)

    state = load_state(issue_id)

    ensure_repair_open(state)

    workspace = workspace_path(issue_id)

    allowed_env = {
        "PATH",
        "SYSTEMROOT",
        "WINDIR",
        "TEMP",
        "TMP",
        "HOME",
        "USERPROFILE",
        "LANG"
    }

    environment = {
        key: value
        for key, value in os.environ.items()
        if key.upper() in allowed_env
    }

    environment["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    environment["PYTHONIOENCODING"] = "utf-8"
    environment["PYTHONDONTWRITEBYTECODE"] = "1"

    tested_hash = source_hash(issue_id)

    try:

        process = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "sandbox/tests",
                "-q",
                "-p",
                "no:cacheprovider"
            ],
            cwd=workspace,
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            shell=False
        )

        result = {
            "passed": process.returncode == 0,
            "exit_code": process.returncode,
            "output": (
                process.stdout + process.stderr
            )[-6000:]
        }

    except subprocess.TimeoutExpired:

        result = {
            "passed": False,
            "exit_code": None,
            "output": "Test execution timed out"
        }

    result["source_hash"] = tested_hash

    state["latest_tests"] = result

    save_state(issue_id, state)

    db.add_audit_log(
        issue_id,
        "AI",
        "repair_tests_executed",
        json.dumps(result)
    )

    return result


def create_review_request(issue_id, summary):

    require_bug(issue_id)

    state = load_state(issue_id)

    ensure_repair_open(state)

    tests = state["latest_tests"]

    if state["attempts"] == 0 or not get_diff(issue_id):
        raise PermissionError("No repair patch available")

    if not tests or not tests["passed"]:
        raise PermissionError(
            "Passing tests are required before review"
        )

    if tests["source_hash"] != source_hash(issue_id):
        raise PermissionError(
            "Source changed after testing. Retest required."
        )

    report = {
        "issue_id": issue_id,
        "summary": summary,
        "status": "awaiting_review",
        "review_type": "local_review_request",
        "diff": get_diff(issue_id),
        "test_results": tests,
        "created_at": db.timestamp()
    }

    workspace = workspace_path(issue_id)

    (workspace / "review_request.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    (workspace / "repair.patch").write_text(
        report["diff"],
        encoding="utf-8"
    )

    state["review_created"] = True

    save_state(issue_id, state)

    db.add_audit_log(
        issue_id,
        "AI",
        "review_request_created",
        summary
    )

    return {
        "stop": True,
        "status": "awaiting_review",
        "reply": (
            "Repair tests passed. A local code review "
            "request and patch have been created. "
            "Human review is required before integration."
        ),
        "report": report
    }


def escalate_repair(issue_id, reason):

    require_bug(issue_id)

    state = load_state(issue_id)

    ensure_repair_open(state)

    tests = state["latest_tests"]

    if not tests or tests["passed"]:
        raise PermissionError(
            "A failed test result is required for escalation"
        )

    if tests["source_hash"] != source_hash(issue_id):
        raise PermissionError(
            "Run tests against the current patch first"
        )

    report = {
        "issue_id": issue_id,
        "reason": reason,
        "attempts": state["attempts"],
        "latest_tests": tests,
        "diff": get_diff(issue_id),
        "investigation_evidence": db.get_evidence(
            issue_id
        ),
        "status": "escalated",
        "created_at": db.timestamp()
    }

    workspace = workspace_path(issue_id)

    (workspace / "escalation.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    state["escalated"] = True

    save_state(issue_id, state)

    db.add_audit_log(
        issue_id,
        "AI",
        "repair_escalated",
        reason
    )

    return {
        "stop": True,
        "status": "escalated",
        "reply": (
            "Autonomous repair could not be validated. "
            "Investigation, attempted changes and "
            "test failures have been saved for "
            "engineering review."
        ),
        "report": report
    }

def advance_repair(issue_id, trace=False):

    issue = db.get_issue(issue_id)

    if not issue:
        return None

    if issue["classification"] != "bug":
        return None

    if not workspace_exists(issue_id):
        return None

    state = load_state(issue_id)

    if state["review_created"]:
        return {
            "stop": True,
            "status": "awaiting_review",
            "reply": "Repair review request already exists."
        }

    if state["escalated"]:
        return {
            "stop": True,
            "status": "escalated",
            "reply": "Repair has already been escalated."
        }

    if state["attempts"] == 0:
        return None

    tests = state["latest_tests"]

    needs_testing = (
        tests is None
        or tests.get("source_hash") != source_hash(issue_id)
    )

    # Automatically test new or changed patches

    if needs_testing:

        if trace:
            print("[Workflow] Running regression tests")

        tests = run_repair_tests(issue_id)

        db.add_evidence(
            issue_id,
            "run_repair_tests",
            {
                "success": True,
                "data": tests,
                "trigger": "automatic"
            }
        )

        if trace:
            print(tests["output"])

    # Passing tests: create human review request

    if tests["passed"]:

        if trace:
            print("[Workflow] Regression tests passed")
            print("[Workflow] Creating review request")

        result = create_review_request(
            issue_id,
            "AI-generated patch passed the available "
            "regression tests. Human review is required "
            "before integration."
        )

        db.add_evidence(
            issue_id,
            "create_review_request",
            {
                "success": True,
                "data": result,
                "trigger": "automatic"
            }
        )

        return result

    # Failed tests with exhausted repair budget

    # Escalate a verified external dependency blocker

    output = tests.get("output", "")

    dependency_failed = (
        state.get("force_failure", False)
        and tests.get("exit_code") == 1
        and re.search(r"\b1 failed\b", output)
        and re.search(
            r"(?m)^FAILED\s+.*test_external_dependency\.py::test_reconciliation_dependency",
            output
        )
        and not re.search(r"\b[1-9]\d* errors?\b", output)
    )

    if dependency_failed:

        if trace:
            print("[Workflow] External dependency failure verified")
            print("[Workflow] Escalating to engineering")

        result = escalate_repair(
            issue_id,
            "Collection regression tests passed, but "
            "the simulated external reconciliation "
            "dependency remains unavailable. "
            "Further collection code changes cannot "
            "resolve this external blocker."
        )

        db.add_evidence(
            issue_id,
            "escalate_repair",
            {
                "success": True,
                "data": result,
                "trigger": "verified_dependency_failure"
            }
        )

        return result

    if state["attempts"] >= MAX_FIX_ATTEMPTS:

        if trace:
            print("[Workflow] Repair budget exhausted")
            print("[Workflow] Escalating to engineering")

        result = escalate_repair(
            issue_id,
            "Regression tests failed after exhausting "
            "the autonomous repair attempt budget."
        )

        db.add_evidence(
            issue_id,
            "escalate_repair",
            {
                "success": True,
                "data": result,
                "trigger": "automatic"
            }
        )

        return result

    # Failed tests: allow AI to reconsider its patch

    if needs_testing:

        return {
            "stop": False,
            "tests": tests
        }

    return None
