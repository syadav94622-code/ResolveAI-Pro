
from core import database as db
from core.agent import run_agent


def main():

    db.init_db()

    print("=" * 50)
    print("ResolveAI Pro - Autonomous AI Agent")
    print("=" * 50)

    print("\n1. Create new issue")
    print("2. Resume existing issue")
    print("3. List existing issues")

    choice = input("\nSelect option: ").strip()

    if choice == "1":

        problem = input(
            "\nDescribe your problem: "
        ).strip()

        if not problem:
            print("Problem cannot be empty.")
            return

        issue_id = db.create_issue(
            title=problem[:80],
            description=problem,
            requester="demo_user"
        )

    elif choice == "2":

        issue_id = input(
            "Enter issue ID: "
        ).strip()

        if not db.get_issue(issue_id):

            print("Issue not found")
            return

        for message in db.get_messages(issue_id):

            print(
                f"{message['role']}: "
                f"{message['content']}"
            )

        update = input(
            "\nAdditional information "
            "(press Enter to resume): "
        ).strip()

        if update:

            db.add_message(
                issue_id,
                "user",
                update
            )

    elif choice == "3":

        for issue in db.list_issues():

            print(
                issue["id"],
                "|",
                issue["classification"],
                "|",
                issue["status"],
                "|",
                issue["title"]
            )

        return

    else:

        print("Invalid option")
        return

    print("\nIssue ID:", issue_id)

    while True:

        result = run_agent(
            issue_id,
            trace=True
        )

        print("\n" + "=" * 50)

        print(
            "ResolveAI:",
            result["reply"]
        )

        issue = db.get_issue(issue_id)

        print(
            "\nClassification:",
            issue["classification"]
        )

        print(
            "Status:",
            result["status"]
        )

        if result["status"] != "gathering_context":
            break

        answer = input("\nYou: ").strip()

        if not answer or answer.lower() == "exit":

            print("Conversation saved.")
            break

        db.add_message(
            issue_id,
            "user",
            answer
        )


if __name__ == "__main__":

    main()
