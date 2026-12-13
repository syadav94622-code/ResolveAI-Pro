from getpass import getpass
from core import governance as gov

import json

from core import database as db
from core.agent import run_agent

from tools.product_tools import (
    prepare_product,
    get_versions,
    approve_prd,
    get_tickets
)


def show(data):

    print(json.dumps(
        data,
        indent=2,
        ensure_ascii=False
    ))



def approve_authenticated(
    issue_id, version, approver, resolution
):

    token = gov.login(
        approver,
        getpass("Approver password: ")
    )

    try:

        return approve_prd(
            issue_id,
            version,
            approver,
            resolution,
            session_token=token
        )

    finally:

        gov.logout(token)


def main():

    db.init_db()

    print("=" * 55)
    print("ResolveAI - Autonomous Product Manager")
    print("=" * 55)

    issue_id = input(
        "\nEnter feature or enhancement issue ID: "
    ).strip()

    issue = db.get_issue(issue_id)

    if not issue:
        print("Issue not found")
        return

    if issue["classification"] not in {
        "feature", "enhancement"
    }:
        print("This issue requires product classification")
        return

    prepare_product(issue_id)

    while True:

        print("\n1. Gather requirements / draft PRD")
        print("2. View PRD version history")
        print("3. Approve latest PRD")
        print("4. View engineering tickets")
        print("5. Exit")

        option = input("\nSelect option: ").strip()

        if option == "1":

            stakeholder = input(
                "Stakeholder name or role: "
            ).strip()

            request = input(
                "Requirement or feedback: "
            ).strip()

            db.add_message(
                issue_id,
                "user",
                f"Stakeholder {stakeholder}: {request}"
            )

            result = run_agent(
                issue_id,
                trace=True
            )

            while result["status"] == "gathering_context":

                print("\nResolveAI:", result["reply"])

                answer = input("\nYou: ").strip()

                if not answer:
                    break

                db.add_message(
                    issue_id,
                    "user",
                    f"Stakeholder {stakeholder}: {answer}"
                )

                result = run_agent(
                    issue_id,
                    trace=True
                )

            print("\nResolveAI:", result["reply"])
            print("Status:", result["status"])

        elif option == "2":

            show(get_versions(issue_id))

        elif option == "3":

            versions = get_versions(issue_id)

            if not versions:
                print("No PRD is available")
                continue

            latest = versions[-1]

            show(latest)

            version = latest["version"]

            approver = input(
                "\nApprover username: "
            ).strip()

            resolution = input(
                "Conflict resolution / approval rationale: "
            ).strip()

            confirmation = input(
                f"Type APPROVE {version} to confirm: "
            ).strip()

            if confirmation != f"APPROVE {version}":

                print("Approval cancelled")
                continue

            try:

                show(approve_authenticated(
                    issue_id,
                    version,
                    approver,
                    resolution
                ))

            except (ValueError, PermissionError) as error:

                print("Approval rejected:", error)

        elif option == "4":

            show(get_tickets(issue_id))

        elif option == "5":

            break

        else:

            print("Invalid option")


if __name__ == "__main__":

    main()
