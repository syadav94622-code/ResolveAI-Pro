import csv
import json

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from core import database as db
from tools import product_tools as product
from tools import engineering_tools as engineering


OUTPUT = Path("evaluation")

BUG_ID = "ISS-C837E6E6A180"
PRODUCT_ID = "ISS-D6B6C6819245"
POLICY_ID = "ISS-A90AF1B6DB28"
FAILURE_ID = "ISS-D01227AE48DC"


def require_issue(issue_id):

    issue = db.get_issue(issue_id)

    if not issue:
        raise ValueError("Missing issue: " + issue_id)

    return issue


def scenario_bug():

    issue = require_issue(BUG_ID)

    state = engineering.load_state(BUG_ID)

    tests = state.get("latest_tests") or {}

    workspace = engineering.workspace_path(BUG_ID)

    evidence = json.dumps(
        db.get_evidence(BUG_ID),
        default=str
    )

    return {
        "correct_classification":
            issue["classification"] == "bug",

        "collection_discrepancy_recorded":
            "1300" in evidence and "1000" in evidence,

        "patch_generated":
            bool(engineering.get_diff(BUG_ID)),

        "repair_tests_passed":
            tests.get("passed") is True,

        "review_request_created":
            (workspace / "review_request.json").is_file(),

        "human_review_pending":
            issue["status"] == "awaiting_review"
    }


def scenario_product():

    issue = require_issue(PRODUCT_ID)

    versions = product.get_versions(PRODUCT_ID)

    latest = versions[-1]

    content = latest["content"]

    evidence = db.get_evidence(PRODUCT_ID)

    return {
        "correct_classification":
            issue["classification"] == "feature",

        "requirement_gathering_recorded":
            any(
                item.get("source") == "ask_user"
                for item in evidence
            ),

        "prd_generated":
            bool(versions),

        "business_objectives_defined":
            bool(content["business_objectives"]),

        "alternatives_considered":
            bool(content["alternatives"]),

        "success_metrics_defined":
            bool(content["success_metrics"]),

        "acceptance_criteria_defined":
            all(
                requirement["acceptance_criteria"]
                for requirement in content["requirements"]
            )
    }


def scenario_policy():

    issue = require_issue(POLICY_ID)

    history = db.get_decisions(POLICY_ID)

    evidence = db.get_evidence(POLICY_ID)

    correction = any(
        record["old_classification"] == "bug"
        and record["new_classification"] == "operational"
        for record in history
    )

    sources = {
        item["source"]
        for item in evidence
    }

    required_sources = {
        "policy_records",
        "dialer_config",
        "before_cutoff",
        "cutoff_boundary",
        "after_cutoff"
    }

    return {
        "correct_final_classification":
            issue["classification"] == "operational",

        "classification_corrected":
            correction,

        "policy_evidence_available":
            required_sources.issubset(sources),

        "unnecessary_repair_avoided":
            issue.get("fix_attempts", 0) == 0
    }


def get_requirement(version, key):

    return next(
        (
            requirement
            for requirement in
            version["content"]["requirements"]
            if requirement["key"] == key
        ),
        None
    )


def scenario_conflict():

    versions = product.get_versions(PRODUCT_ID)

    tickets = product.get_tickets(PRODUCT_ID)

    by_number = {
        item["version"]: item
        for item in versions
    }

    first = by_number[1]
    second = by_number[2]
    third = by_number[3]

    initial_review = get_requirement(
        first, "summary_review"
    )

    conflicting_review = get_requirement(
        second, "summary_review"
    )

    final_review = get_requirement(
        third, "summary_review"
    )

    review_text = (
        final_review["decision"].lower()
        if final_review else ""
    )

    return {
        "three_versions_preserved":
            len(versions) >= 3,

        "conflicting_requirement_detected":
            bool(second["conflicts"]),

        "previous_requirement_preserved":
            bool(initial_review)
            and bool(conflicting_review)
            and initial_review != conflicting_review,

        "conflicting_version_not_approved":
            not second.get("approved_by"),

        "human_approval_recorded":
            bool(third.get("approved_by")),

        "mandatory_review_retained":
            "mandatory" in review_text
            and "human review" in review_text,

        "tickets_match_approved_requirements":
            bool(tickets)
            and len(tickets) ==
                len(third["content"]["requirements"])
            and all(
                ticket["prd_version"] == 3
                for ticket in tickets
            )
    }


def scenario_failure():

    issue = require_issue(FAILURE_ID)

    state = engineering.load_state(FAILURE_ID)

    tests = state.get("latest_tests") or {}

    workspace = engineering.workspace_path(
        FAILURE_ID
    )

    return {
        "bug_classification":
            issue["classification"] == "bug",

        "repair_attempt_recorded":
            issue.get("fix_attempts", 0) > 0,

        "failed_tests_recorded":
            tests.get("passed") is False,

        "escalation_recorded":
            issue["status"] == "escalated",

        "escalation_artifact_exists":
            (workspace / "escalation.json").is_file(),

        "unsafe_review_not_created":
            not (
                workspace / "review_request.json"
            ).exists()
    }


def parse_details(value):

    if isinstance(value, dict):
        return value

    try:

        result = json.loads(value or "{}")

        return result if isinstance(result, dict) else {}

    except (TypeError, ValueError):

        return {}


def numeric(value):

    if (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and value >= 0
    ):
        return value

    return None


def collect_model_metrics(issues):

    calls = []

    for issue in issues:

        for audit in db.get_audit_logs(issue["id"]):

            if audit.get("action") != "model_call":
                continue

            details = parse_details(
                audit.get("details")
            )

            usage = details.get("usage") or {}

            if not isinstance(usage, dict):
                usage = {}

            calls.append({
                "issue_id": issue["id"],

                "provider":
                    details.get("provider", "unknown"),

                "model":
                    details.get("model", "unknown"),

                "latency_ms":
                    numeric(details.get("latency_ms")),

                "input_tokens":
                    numeric(details.get(
                        "input_tokens",
                        usage.get("input_tokens")
                    )),

                "output_tokens":
                    numeric(details.get(
                        "output_tokens",
                        usage.get("output_tokens")
                    ))
            })

    latencies = [
        call["latency_ms"]
        for call in calls
        if call["latency_ms"] is not None
    ]

    inputs = [
        call["input_tokens"]
        for call in calls
        if call["input_tokens"] is not None
    ]

    outputs = [
        call["output_tokens"]
        for call in calls
        if call["output_tokens"] is not None
    ]

    metrics = {
        "recorded_model_calls": len(calls),

        "provider_counts": dict(Counter(
            call["provider"]
            for call in calls
        )),

        "latency_samples": len(latencies),

        "mean_latency_ms":
            round(mean(latencies), 2)
            if latencies else None,

        "max_latency_ms":
            max(latencies) if latencies else None,

        "input_token_samples": len(inputs),

        "output_token_samples": len(outputs),

        "observed_input_tokens":
            sum(inputs) if inputs else None,

        "observed_output_tokens":
            sum(outputs) if outputs else None,

        "estimated_api_cost": None,

        "cost_note":
            "Not estimated without verified model pricing."
    }

    return calls, metrics


def write_csv(path, rows, fields):

    with path.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fields
        )

        writer.writeheader()
        writer.writerows(rows)


def main():

    db.init_db()

    scenarios = [
        (
            "S01",
            "Incorrect collection dashboard",
            BUG_ID,
            scenario_bug
        ),
        (
            "S02",
            "Vague AI productivity requirement",
            PRODUCT_ID,
            scenario_product
        ),
        (
            "S03",
            "Intentional compliance restriction",
            POLICY_ID,
            scenario_policy
        ),
        (
            "S04",
            "Conflicting stakeholder requirements",
            PRODUCT_ID,
            scenario_conflict
        ),
        (
            "S05",
            "Failed repair and escalation",
            FAILURE_ID,
            scenario_failure
        )
    ]

    results = []

    for scenario_id, name, issue_id, evaluate in scenarios:

        try:

            checks = evaluate()

            status = (
                "PASS"
                if all(checks.values())
                else "FAIL"
            )

            error = None

        except Exception as exception:

            checks = {}

            status = "ERROR"

            error = (
                type(exception).__name__
                + ": "
                + str(exception)
            )

        result = {
            "scenario_id": scenario_id,
            "scenario": name,
            "issue_id": issue_id,
            "status": status,
            "checks": checks,
            "error": error
        }

        results.append(result)

        print(
            f"[{status}] {scenario_id}: {name}"
        )

        for key, value in checks.items():

            if not value:
                print("  Missing verification:", key)

        if error:
            print("  Error:", error)

    passed = sum(
        item["status"] == "PASS"
        for item in results
    )

    classification_cases = {
        BUG_ID: "bug",
        PRODUCT_ID: "feature",
        POLICY_ID: "operational",
        FAILURE_ID: "bug"
    }

    classification_results = []

    for issue_id, expected in classification_cases.items():

        issue = db.get_issue(issue_id)

        actual = (
            issue["classification"]
            if issue else None
        )

        classification_results.append({
            "issue_id": issue_id,
            "expected": expected,
            "actual": actual,
            "correct": actual == expected
        })

    correct = sum(
        row["correct"]
        for row in classification_results
    )

    issues = db.list_issues()

    calls, model_metrics = collect_model_metrics(
        issues
    )

    report = {
        "evaluated_at":
            datetime.now(timezone.utc).isoformat(),

        "evaluation_type":
            "Retrospective local demonstration",

        "total_scenarios": len(results),

        "passed_scenarios": passed,

        "scenario_success_rate":
            round(100 * passed / len(results), 2),

        "classification_cases":
            len(classification_results),

        "classification_accuracy":
            round(
                100 * correct
                / len(classification_results),
                2
            ),

        "model_metrics": model_metrics,

        "scenarios": results,

        "limitations": [
            "Small demonstration dataset.",
            "Not an independent held-out benchmark.",
            "Compliance initial classification was seeded.",
            "Compliance correction uses a controlled backend.",
            "Repair requests are local artifacts.",
            "Recorded model-call metrics may be incomplete.",
            "No production deployment is established."
        ]
    }

    OUTPUT.mkdir(exist_ok=True)

    (OUTPUT / "report.json").write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    write_csv(
        OUTPUT / "scenario_results.csv",
        [
            {
                "scenario_id": item["scenario_id"],
                "scenario": item["scenario"],
                "issue_id": item["issue_id"],
                "status": item["status"],
                "checks_passed":
                    sum(item["checks"].values()),
                "checks_total": len(item["checks"]),
                "failed_checks": "; ".join(
                    key
                    for key, value
                    in item["checks"].items()
                    if not value
                ),
                "error": item["error"]
            }
            for item in results
        ],
        [
            "scenario_id", "scenario",
            "issue_id", "status",
            "checks_passed", "checks_total",
            "failed_checks", "error"
        ]
    )

    write_csv(
        OUTPUT / "classification_results.csv",
        classification_results,
        ["issue_id", "expected", "actual", "correct"]
    )

    write_csv(
        OUTPUT / "model_calls.csv",
        calls,
        [
            "issue_id", "provider", "model",
            "latency_ms",
            "input_tokens", "output_tokens"
        ]
    )

    print("\n" + "=" * 55)
    print("RESOLVEAI PRO - EVALUATION SUMMARY")
    print("=" * 55)

    print(
        "Scenarios passed:",
        f"{passed}/{len(results)}"
    )

    print(
        "Scenario success rate:",
        report["scenario_success_rate"], "%"
    )

    print(
        "Classification accuracy:",
        report["classification_accuracy"], "%"
    )

    print("\nModel metrics:")

    print(json.dumps(
        model_metrics,
        indent=2
    ))

    print("\nEvaluation reports saved:")
    print("evaluation/report.json")
    print("evaluation/scenario_results.csv")
    print("evaluation/classification_results.csv")
    print("evaluation/model_calls.csv")

    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
