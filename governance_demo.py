import json
import argparse
from getpass import getpass

from core import database as db
from core import governance as gov


def show(value):

    print(json.dumps(
        value,
        indent=2,
        ensure_ascii=False
    ))


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--bootstrap", action="store_true"
    )

    args = parser.parse_args()

    db.init_db()
    gov.init_governance_db()

    if args.bootstrap:

        username = input(
            "Initial admin username: "
        ).strip()

        password = getpass("Password: ")

        if password != getpass("Repeat password: "):
            print("Passwords do not match")
            return

        gov.bootstrap_admin(username, password)

        print("[SUCCESS] Administrator created")

        return

    username = input("Username: ").strip()

    token = gov.login(
        username,
        getpass("Password: ")
    )

    try:

        show(gov.get_actor(token))

        while True:

            print("\n=== ResolveAI Governance ===")
            print("1. Create user")
            print("2. View issue")
            print("3. Assign issue owner")
            print("4. Record or clear blocker")
            print("5. Scan follow-ups")
            print("6. Run compliance demonstration")
            print("7. Search verified memory")
            print("8. Validate and close issue")
            print("9. Reopen issue")
            print("10. Publish verified lesson")
            print("0. Exit")

            option = input(
                "Select option: "
            ).strip()

            try:

                if option == "0":
                    break

                elif option == "1":

                    name = input("New username: ").strip()
                    role = input("Role: ").strip()

                    password = getpass("Password: ")

                    gov.create_user(
                        token, name, password, role
                    )

                    print("User created")

                elif option == "2":

                    show(gov.view_issue(
                        token,
                        input("Issue ID: ").strip()
                    ))

                elif option == "3":

                    issue_id = input("Issue ID: ").strip()

                    owner = input("Owner username: ").strip()

                    show(gov.assign_issue(
                        token, issue_id, owner
                    ))

                elif option == "4":

                    issue_id = input("Issue ID: ").strip()

                    blocker = input(
                        "Blocker (blank clears): "
                    )

                    gov.set_blocker(
                        token, issue_id, blocker
                    )

                    print("Blocker updated")

                elif option == "5":

                    show(gov.scan_followups(token))

                elif option == "6":

                    actor = gov.require_permission(
                        token, "investigate"
                    )

                    issue_id = db.create_issue(
                        "Calls blocked after 7 PM",
                        "Controlled evaluation: agents "
                        "report outbound calls blocked "
                        "after 19:00.",
                        actor["username"]
                    )

                    db.update_classification(
                        issue_id,
                        "bug",
                        "Initial provisional bug hypothesis "
                        "for the compliance demonstration"
                    )

                    result = gov.investigate_call_policy(
                        token, issue_id
                    )

                    print("Issue ID:", issue_id)

                    show(result)

                    print("\nClassification history:")

                    show(db.get_decisions(issue_id))

                    if result["status"] == "analysis_ready":

                        gov.publish_lesson(
                            token,
                            issue_id,
                            "CALL-001 evening call restriction",
                            "Calls at or after 19:00 are "
                            "intentionally blocked by CALL-001. "
                            "Verify the current policy before "
                            "treating this behaviour as a bug.",
                            result["evidence_ids"]
                        )

                        print(
                            "[SUCCESS] Verified lesson saved"
                        )

                elif option == "7":

                    show(gov.search_lessons(
                        input("Search query: ")
                    ))

                elif option == "8":

                    issue_id = input("Issue ID: ").strip()

                    note = input(
                        "Human validation and integration "
                        "confirmation: "
                    )

                    show(gov.validate_and_close(
                        token, issue_id, note
                    ))

                elif option == "9":

                    issue_id = input("Issue ID: ").strip()

                    reason = input("Reason: ")

                    show(gov.reopen_issue(
                        token, issue_id, reason
                    ))

                elif option == "10":

                    issue_id = input("Issue ID: ").strip()

                    gov.require_issue_access(
                        token,
                        issue_id,
                        "publish_memory"
                    )

                    title = input("Lesson title: ")

                    content = input(
                        "Verified, non-sensitive lesson: "
                    )

                    ids = [
                        int(value)
                        for value in input(
                            "Evidence IDs, comma separated: "
                        ).split(",")
                    ]

                    gov.publish_lesson(
                        token, issue_id,
                        title, content, ids
                    )

                    print("Lesson published")

                else:

                    print("Invalid option")

            except Exception as error:

                print(
                    "Action failed:",
                    type(error).__name__,
                    str(error)
                )

    finally:

        gov.logout(token)


if __name__ == "__main__":
    main()
