import os
import re
import json
import hmac
import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from core import database as db


ROLE_PERMISSIONS = {
    "admin": {
        "manage_users", "view", "assign",
        "approve_prd", "block", "resolve",
        "reopen", "publish_memory", "followups",
        "investigate"
    },
    "product_manager": {
        "view", "assign", "approve_prd",
        "block", "reopen", "followups"
    },
    "engineer": {
        "view", "block", "resolve", "reopen",
        "publish_memory", "investigate"
    },
    "stakeholder": {
        "view", "reopen"
    }
}


def init_governance_db():

    with db.get_connection() as conn:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS governance_users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                role TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS governance_sessions (
                token_hash TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY(username)
                    REFERENCES governance_users(username)
            );

            CREATE TABLE IF NOT EXISTS issue_ownership (
                issue_id TEXT PRIMARY KEY,
                owner TEXT NOT NULL,
                assigned_by TEXT NOT NULL,
                blocker TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                FOREIGN KEY(issue_id) REFERENCES issues(id),
                FOREIGN KEY(owner)
                    REFERENCES governance_users(username)
            );

            CREATE TABLE IF NOT EXISTS issue_followups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                issue_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                owner TEXT,
                due_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                source_updated_at TEXT NOT NULL,
                UNIQUE(issue_id, kind, source_updated_at),
                FOREIGN KEY(issue_id) REFERENCES issues(id)
            );

            CREATE TABLE IF NOT EXISTS verified_lessons (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                issue_id TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT NOT NULL,
                evidence_ids TEXT NOT NULL,
                verified_by TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(issue_id, title),
                FOREIGN KEY(issue_id) REFERENCES issues(id)
            );
        """)


def password_hash(password, salt):

    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        600000
    ).hex()


def token_hash(token):

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def insert_user(conn, username, password, role):

    if role not in ROLE_PERMISSIONS:
        raise ValueError("Invalid role")

    if not re.fullmatch(
        r"[a-zA-Z0-9_.-]{3,64}", username
    ):
        raise ValueError("Invalid username")

    if len(password) < 12:
        raise ValueError(
            "Password must contain at least 12 characters"
        )

    salt = secrets.token_hex(16)

    conn.execute("""
        INSERT INTO governance_users
        VALUES (?, ?, ?, ?, ?)
    """, (
        username,
        password_hash(password, salt),
        salt,
        role,
        db.timestamp()
    ))


def bootstrap_admin(username, password):

    init_governance_db()

    with db.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        count = conn.execute("""
            SELECT COUNT(*) FROM governance_users
        """).fetchone()[0]

        if count:
            raise PermissionError(
                "Initial administrator already exists"
            )

        insert_user(
            conn, username, password, "admin"
        )


def login(username, password):

    init_governance_db()

    with db.get_connection() as conn:

        user = conn.execute("""
            SELECT * FROM governance_users
            WHERE username = ?
        """, (username,)).fetchone()

        salt = user["salt"] if user else "00" * 16

        candidate = password_hash(password, salt)

        if not user or not hmac.compare_digest(
            user["password_hash"],
            candidate
        ):
            raise PermissionError("Invalid credentials")

        token = secrets.token_urlsafe(32)

        expiry = (
            datetime.now(timezone.utc)
            + timedelta(hours=8)
        ).isoformat()

        conn.execute("""
            INSERT INTO governance_sessions
            VALUES (?, ?, ?)
        """, (
            token_hash(token),
            username,
            expiry
        ))

    return token


def logout(token):

    if not token:
        return

    with db.get_connection() as conn:

        conn.execute("""
            DELETE FROM governance_sessions
            WHERE token_hash = ?
        """, (token_hash(token),))


def get_actor(token):

    if not token or not isinstance(token, str):
        raise PermissionError(
            "Authenticated session required"
        )

    init_governance_db()

    with db.get_connection() as conn:

        row = conn.execute("""
            SELECT u.username, u.role, s.expires_at
            FROM governance_sessions s
            JOIN governance_users u
            ON s.username = u.username
            WHERE s.token_hash = ?
        """, (token_hash(token),)).fetchone()

    if not row:
        raise PermissionError("Invalid session")

    if datetime.fromisoformat(
        row["expires_at"]
    ) <= datetime.now(timezone.utc):

        raise PermissionError("Session expired")

    return {
        "username": row["username"],
        "role": row["role"]
    }


def require_permission(token, permission):

    actor = get_actor(token)

    if permission not in ROLE_PERMISSIONS[
        actor["role"]
    ]:
        raise PermissionError(
            "Role does not permit: " + permission
        )

    return actor


def create_user(token, username, password, role):

    require_permission(token, "manage_users")

    with db.get_connection() as conn:

        insert_user(
            conn, username, password, role
        )


def get_ownership(issue_id):

    init_governance_db()

    with db.get_connection() as conn:

        row = conn.execute("""
            SELECT * FROM issue_ownership
            WHERE issue_id = ?
        """, (issue_id,)).fetchone()

    return dict(row) if row else None


def require_issue_access(
    token, issue_id, permission="view"
):

    actor = require_permission(token, permission)

    issue = db.get_issue(issue_id)

    if not issue:
        raise ValueError("Issue not found")

    ownership = get_ownership(issue_id)

    if actor["role"] == "stakeholder":

        allowed = {
            issue["requester"],
            ownership["owner"] if ownership else None
        }

        if actor["username"] not in allowed:
            raise PermissionError(
                "Issue access denied"
            )

    return actor, issue


def view_issue(token, issue_id):

    require_issue_access(token, issue_id)

    return {
        "issue": db.get_issue(issue_id),
        "ownership": get_ownership(issue_id),
        "decisions": db.get_decisions(issue_id)
    }


def assign_issue(token, issue_id, owner):

    actor, issue = require_issue_access(
        token, issue_id, "assign"
    )

    with db.get_connection() as conn:

        user = conn.execute("""
            SELECT role FROM governance_users
            WHERE username = ?
        """, (owner,)).fetchone()

        if not user:
            raise ValueError("Owner does not exist")

        if user["role"] == "stakeholder":
            raise PermissionError(
                "Owner must have an operational role"
            )

        conn.execute("""
            INSERT INTO issue_ownership (
                issue_id, owner, assigned_by, updated_at
            )
            VALUES (?, ?, ?, ?)
            ON CONFLICT(issue_id) DO UPDATE SET
                owner = excluded.owner,
                assigned_by = excluded.assigned_by,
                updated_at = excluded.updated_at
        """, (
            issue_id,
            owner,
            actor["username"],
            db.timestamp()
        ))

    db.add_audit_log(
        issue_id,
        actor["username"],
        "owner_assigned",
        owner
    )

    return get_ownership(issue_id)


def set_blocker(token, issue_id, blocker):

    actor, issue = require_issue_access(
        token, issue_id, "block"
    )

    if not get_ownership(issue_id):
        raise ValueError(
            "Assign an owner before recording blockers"
        )

    with db.get_connection() as conn:

        conn.execute("""
            UPDATE issue_ownership
            SET blocker = ?, updated_at = ?
            WHERE issue_id = ?
        """, (
            blocker.strip(),
            db.timestamp(),
            issue_id
        ))

    db.add_audit_log(
        issue_id,
        actor["username"],
        "blocker_updated",
        blocker
    )


def change_status(issue_id, status):

    with db.get_connection() as conn:

        conn.execute("""
            UPDATE issues
            SET status = ?, updated_at = ?
            WHERE id = ?
        """, (
            status,
            db.timestamp(),
            issue_id
        ))


def validate_and_close(
    token, issue_id, validation_note
):

    actor, issue = require_issue_access(
        token, issue_id, "resolve"
    )

    ownership = get_ownership(issue_id)

    if not ownership:
        raise PermissionError(
            "Issue requires an assigned owner"
        )

    if (
        actor["role"] != "admin"
        and ownership["owner"] != actor["username"]
    ):
        raise PermissionError(
            "Only assigned engineer or admin may close"
        )

    if ownership["blocker"]:
        raise PermissionError(
            "Clear unresolved blockers first"
        )

    if len(validation_note.strip()) < 15:
        raise ValueError(
            "Provide actual validation findings"
        )

    if issue["classification"] in {
        "operational", "duplicate"
    }:
        if issue["status"] != "analysis_ready":
            raise PermissionError(
                "Complete investigation first"
            )

    elif issue["classification"] == "bug":

        if issue["status"] != "awaiting_review":
            raise PermissionError(
                "Bug requires reviewed repair first"
            )

        # The engineer must manually confirm integration
        # and validation. Local tests alone are insufficient.

    else:

        raise PermissionError(
            "This issue type requires a separate "
            "implementation completion workflow"
        )

    evidence_id = db.add_evidence(
        issue_id,
        "human_validation",
        {
            "validated_by": actor["username"],
            "note": validation_note,
            "type": "human_attestation"
        }
    )

    change_status(issue_id, "resolved")

    db.add_audit_log(
        issue_id,
        actor["username"],
        "issue_resolved",
        json.dumps({
            "evidence_id": evidence_id
        })
    )

    return {
        "status": "resolved",
        "validation_evidence": evidence_id
    }


def reopen_issue(token, issue_id, reason):

    actor, issue = require_issue_access(
        token, issue_id, "reopen"
    )

    if issue["status"] != "resolved":
        raise PermissionError(
            "Only resolved issues can be reopened"
        )

    if not reason.strip():
        raise ValueError("Reopen reason required")

    db.add_message(
        issue_id,
        "user",
        actor["username"] + ": " + reason
    )

    change_status(issue_id, "reopened")

    db.add_audit_log(
        issue_id,
        actor["username"],
        "issue_reopened",
        reason
    )

    return {"status": "reopened"}


FOLLOWUP_RULES = {
    "gathering_context": ("stakeholder_response", 24),
    "awaiting_review": ("engineering_review", 24),
    "stakeholder_review": ("conflict_resolution", 24),
    "prd_ready": ("prd_approval", 24),
    "escalated": ("engineering_escalation", 12),
    "blocked": ("blocked_issue", 12),
    "paused": ("resume_investigation", 12),
    "reopened": ("reopened_issue", 12),
    "analysis_ready": ("next_action", 24)
}


def scan_followups(token, now=None):

    require_permission(token, "followups")

    now = now or datetime.now(timezone.utc)

    issues = db.list_issues()

    for issue in issues:

        issue_id = issue["id"]

        ownership = get_ownership(issue_id)

        owner = (
            ownership["owner"]
            if ownership else None
        )

        rule = FOLLOWUP_RULES.get(
            issue["status"]
        )

        if (
            ownership
            and ownership["blocker"]
            and issue["status"] != "resolved"
        ):
            rule = ("recorded_blocker", 12)

        revision = issue["updated_at"]

        if ownership:
            revision = max(
                revision,
                ownership["updated_at"]
            )

        with db.get_connection() as conn:

            conn.execute("""
                UPDATE issue_followups
                SET status = 'superseded'
                WHERE issue_id = ?
                AND status = 'pending'
                AND source_updated_at != ?
            """, (issue_id, revision))

            if not rule:

                conn.execute("""
                    UPDATE issue_followups
                    SET status = 'superseded'
                    WHERE issue_id = ?
                    AND status = 'pending'
                """, (issue_id,))

                continue

            kind, hours = rule

            updated = datetime.fromisoformat(
                revision
            )

            due = (
                updated + timedelta(hours=hours)
            ).isoformat()

            conn.execute("""
                INSERT OR IGNORE INTO issue_followups (
                    issue_id, kind, owner, due_at,
                    source_updated_at
                )
                VALUES (?, ?, ?, ?, ?)
            """, (
                issue_id, kind, owner,
                due, revision
            ))

    with db.get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM issue_followups
            WHERE status = 'pending'
            ORDER BY due_at
        """).fetchall()

    result = []

    for row in rows:

        item = dict(row)

        item["overdue"] = (
            datetime.fromisoformat(
                item["due_at"]
            ) <= now
        )

        result.append(item)

    return result


def publish_lesson(
    token, issue_id, title, content, evidence_ids
):

    actor, issue = require_issue_access(
        token, issue_id, "publish_memory"
    )

    known_ids = {
        item["id"]
        for item in db.get_evidence(issue_id)
    }

    if not evidence_ids or not set(
        evidence_ids
    ).issubset(known_ids):

        raise ValueError(
            "Verified evidence references required"
        )

    if not title.strip() or not content.strip():
        raise ValueError(
            "Lesson title and content required"
        )

    with db.get_connection() as conn:

        conn.execute("""
            INSERT OR IGNORE INTO verified_lessons (
                issue_id, title, content, evidence_ids,
                verified_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            issue_id,
            title,
            content,
            json.dumps(evidence_ids),
            actor["username"],
            db.timestamp()
        ))

    db.add_audit_log(
        issue_id,
        actor["username"],
        "verified_lesson_published",
        title
    )


def search_lessons(query):

    init_governance_db()

    query_words = set(
        re.findall(r"\w+", query.lower())
    )

    matches = []

    with db.get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM verified_lessons
            ORDER BY id DESC
            LIMIT 100
        """).fetchall()

    for row in rows:

        item = dict(row)

        words = set(re.findall(
            r"\w+",
            (
                item["title"]
                + " "
                + item["content"]
            ).lower()
        ))

        score = len(query_words & words)

        if score:

            item["score"] = score

            item["evidence_ids"] = json.loads(
                item["evidence_ids"]
            )

            matches.append(item)

    matches.sort(
        key=lambda item: item["score"],
        reverse=True
    )

    return matches[:3]


def investigate_call_policy(token, issue_id):

    actor, issue = require_issue_access(
        token, issue_id, "investigate"
    )

    from tools.investigation_tools import (
        call_api, check_dialer
    )

    policies = call_api("/policies")
    config = call_api("/dialer/config")

    before = check_dialer("18:00")
    boundary = check_dialer("19:00")
    after = check_dialer("20:00")

    evidence_ids = []

    observations = {
        "policy_records": policies,
        "dialer_config": config,
        "before_cutoff": before,
        "cutoff_boundary": boundary,
        "after_cutoff": after
    }

    for source, data in observations.items():

        evidence_ids.append(
            db.add_evidence(
                issue_id,
                source,
                {"success": True, "data": data}
            )
        )

    policy_text = json.dumps(policies)

    verified = (
        "CALL-001" in policy_text
        and "19:00" in json.dumps(
            [policies, config]
        )
        and before.get("allowed") is True
        and boundary.get("allowed") is False
        and after.get("allowed") is False
        and after.get("policy_id") == "CALL-001"
    )

    if not verified:

        change_status(issue_id, "blocked")

        return {
            "status": "blocked",
            "reason": (
                "Policy behaviour could not be verified"
            ),
            "evidence_ids": evidence_ids
        }

    reason = (
        "Calls before 19:00 are permitted. "
        "Calls at and after 19:00 are blocked "
        "under the documented CALL-001 policy. "
        "The observed behaviour is intentional, "
        "not a software defect."
    )

    db.update_classification(
        issue_id,
        "operational",
        reason + " Evidence: " + str(evidence_ids)
    )

    change_status(issue_id, "analysis_ready")

    db.add_audit_log(
        issue_id,
        actor["username"],
        "compliance_policy_verified",
        reason
    )

    return {
        "classification": "operational",
        "status": "analysis_ready",
        "reason": reason,
        "evidence_ids": evidence_ids
    }
