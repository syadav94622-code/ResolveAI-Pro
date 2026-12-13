
import sqlite3
import os
import uuid
import json

from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = Path(
    os.getenv("DATABASE_PATH", "data/resolveai.db")
)

if not DB_PATH.is_absolute():
    DB_PATH = BASE_DIR / DB_PATH


def timestamp():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():

    with get_connection() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS issues (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            requester TEXT NOT NULL,
            classification TEXT DEFAULT 'unknown',
            status TEXT DEFAULT 'new',
            priority TEXT DEFAULT 'medium',
            fix_attempts INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(issue_id) REFERENCES issues(id)
        );

        CREATE TABLE IF NOT EXISTS evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            source TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(issue_id) REFERENCES issues(id)
        );

        CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            old_classification TEXT,
            new_classification TEXT,
            reasoning TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(issue_id) REFERENCES issues(id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            issue_id TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY(issue_id) REFERENCES issues(id)
        );

        CREATE TABLE IF NOT EXISTS knowledge (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL,
            source TEXT,
            version INTEGER DEFAULT 1,
            created_at TEXT NOT NULL
        );
        """)


def create_issue(title, description, requester):

    issue_id = "ISS-" + uuid.uuid4().hex[:12].upper()
    now = timestamp()

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO issues
            (id, title, description, requester,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            issue_id,
            title,
            description,
            requester,
            now,
            now
        ))

        conn.execute("""
            INSERT INTO messages
            (issue_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
        """, (issue_id, "user", description, now))

        conn.execute("""
            INSERT INTO audit_logs
            (issue_id, actor, action, details, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            issue_id,
            requester,
            "issue_created",
            title,
            now
        ))

    return issue_id


def get_issue(issue_id):

    with get_connection() as conn:

        row = conn.execute(
            "SELECT * FROM issues WHERE id = ?",
            (issue_id,)
        ).fetchone()

        return dict(row) if row else None


def list_issues():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM issues
            ORDER BY created_at DESC
        """).fetchall()

        return [dict(row) for row in rows]


def add_message(issue_id, role, content):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO messages
            (issue_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            issue_id,
            role,
            content,
            timestamp()
        ))


def get_messages(issue_id):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM messages
            WHERE issue_id = ?
            ORDER BY id
        """, (issue_id,)).fetchall()

        return [dict(row) for row in rows]


def add_evidence(issue_id, source, content):

    with get_connection() as conn:

        cursor = conn.execute("""
            INSERT INTO evidence
            (issue_id, source, content, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            issue_id,
            source,
            json.dumps(content, ensure_ascii=False),
            timestamp()
        ))

        return cursor.lastrowid


def get_evidence(issue_id):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM evidence
            WHERE issue_id = ?
            ORDER BY id
        """, (issue_id,)).fetchall()

        return [dict(row) for row in rows]


def update_classification(issue_id, classification, reasoning):

    allowed = {
        "bug", "feature", "enhancement",
        "operational", "duplicate", "unknown"
    }

    if classification not in allowed:
        raise ValueError("Invalid classification")

    with get_connection() as conn:

        issue = conn.execute(
            "SELECT classification FROM issues WHERE id = ?",
            (issue_id,)
        ).fetchone()

        if issue is None:
            raise ValueError("Issue not found")

        now = timestamp()

        conn.execute("""
            INSERT INTO decisions
            (issue_id, old_classification,
             new_classification, reasoning, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            issue_id,
            issue["classification"],
            classification,
            reasoning,
            now
        ))

        conn.execute("""
            UPDATE issues
            SET classification = ?, updated_at = ?
            WHERE id = ?
        """, (classification, now, issue_id))


def get_decisions(issue_id):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM decisions
            WHERE issue_id = ?
            ORDER BY id
        """, (issue_id,)).fetchall()

        return [dict(row) for row in rows]


def add_audit_log(issue_id, actor, action, details=""):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO audit_logs
            (issue_id, actor, action, details, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            issue_id,
            actor,
            action,
            details,
            timestamp()
        ))


def get_audit_logs(issue_id):

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM audit_logs
            WHERE issue_id = ?
            ORDER BY id
        """, (issue_id,)).fetchall()

        return [dict(row) for row in rows]


if __name__ == "__main__":
    init_db()
    print("ResolveAI database initialized successfully.")
    print("Database location:", DB_PATH)
