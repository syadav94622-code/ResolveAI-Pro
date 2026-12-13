
import re

from pathlib import Path
from core import database as db


BASE_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_DIR = BASE_DIR / "knowledge"


def tokenize(text):

    return set(
        re.findall(r"\b\w+\b", text.lower())
    )


def search_knowledge(query):

    query_words = tokenize(query)
    documents = []

    for path in KNOWLEDGE_DIR.glob("*.md"):

        content = path.read_text(encoding="utf-8")

        score = len(
            query_words & tokenize(content)
        )

        if score > 0:
            documents.append({
                "source": path.name,
                "content": content[:4000],
                "score": score
            })

    with db.get_connection() as conn:

        rows = conn.execute(
            "SELECT * FROM knowledge"
        ).fetchall()

    for row in rows:

        item = dict(row)

        score = len(
            query_words & tokenize(
                item["title"] + " " + item["content"]
            )
        )

        if score > 0:
            documents.append({
                "source": item["source"] or item["title"],
                "content": item["content"][:4000],
                "version": item["version"],
                "score": score
            })

    documents.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return documents[:3]


def find_duplicates(issue_id, query):

    current_issue = db.get_issue(issue_id)

    if current_issue is None:
        raise ValueError("Issue not found")

    query_words = tokenize(query)
    matches = []

    for issue in db.list_issues():

        if issue["id"] == issue_id:
            continue

        if issue["requester"] != current_issue["requester"]:
            continue

        issue_words = tokenize(
            issue["title"] + " " + issue["description"]
        )

        union = query_words | issue_words

        if not union:
            continue

        similarity = len(
            query_words & issue_words
        ) / len(union)

        if similarity >= 0.2:

            matches.append({
                "issue_id": issue["id"],
                "title": issue["title"],
                "description": issue["description"],
                "classification": issue["classification"],
                "status": issue["status"],
                "similarity": round(similarity, 3)
            })

    matches.sort(
        key=lambda item: item["similarity"],
        reverse=True
    )

    return matches[:5]
