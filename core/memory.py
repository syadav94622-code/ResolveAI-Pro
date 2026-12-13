
from core import database as db


def load_context(issue_id):

    issue = db.get_issue(issue_id)

    if issue is None:
        raise ValueError("Issue not found")

    return {
        "issue": issue,
        "messages": db.get_messages(issue_id)[-30:],
        "evidence": db.get_evidence(issue_id)[-15:],
        "decisions": db.get_decisions(issue_id)[-10:]
    }
