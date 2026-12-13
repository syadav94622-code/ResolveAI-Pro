
from core import database as db
from core.agent import run_agent

from tools.engineering_tools import (
    prepare_workspace,
    workspace_path
)


def main():

    db.init_db()

    print("=" * 55)
    print("ResolveAI - Autonomous Engineering Repair")
    print("=" * 55)

    issue_id = input(
        "\nEnter existing bug issue ID: "
    ).strip()

    issue = db.get_issue(issue_id)

    if not issue:

        print("Issue not found")
        return

    if issue["classification"] != "bug":

        print("Only classified bugs can be repaired")
        return

    if issue["status"] in {
        "awaiting_review",
        "escalated"
    }:

        print("Repair already completed or escalated.")
        return

    print("\n1. Normal repair")
    print("2. Repair with unavailable dependency")

    mode = input("\nSelect mode: ").strip()

    if mode not in {"1", "2"}:

        print("Invalid mode")
        return

    prepare_workspace(
        issue_id,
        force_failure=(mode == "2")
    )

    db.add_message(
        issue_id,
        "user",
        (
            "Repair the identified bug using the "
            "authorised repair workspace. Apply the "
            "smallest justified correction, run actual "
            "tests and prepare a human-review request "
            "or escalate if validation fails. "
            "Do not modify the original application."
        )
    )

    result = run_agent(
        issue_id,
        trace=True
    )

    print("\n" + "=" * 55)

    print("ResolveAI:", result["reply"])

    print("Status:", result["status"])

    print(
        "Workspace:",
        workspace_path(issue_id)
    )


if __name__ == "__main__":

    main()
