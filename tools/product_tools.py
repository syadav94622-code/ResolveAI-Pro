from core import governance as gov
import json

from pydantic import Field

from core import database as db
from core.schemas import StrictArguments, EmptyArguments


PRODUCT_TYPES = {"feature", "enhancement"}


class Requirement(StrictArguments):

    key: str = Field(
        pattern=r"^[a-z][a-z0-9_]{1,63}$"
    )

    decision: str = Field(min_length=1)

    acceptance_criteria: list[str] = Field(
        min_length=1
    )


class PRDArguments(StrictArguments):

    title: str
    problem_statement: str

    target_users: list[str] = Field(min_length=1)
    business_objectives: list[str] = Field(min_length=1)

    proposed_solution: str

    alternatives: list[str] = Field(min_length=1)

    requirements: list[Requirement] = Field(
        min_length=1
    )

    success_metrics: list[str] = Field(min_length=1)
    risks: list[str]
    dependencies: list[str]
    out_of_scope: list[str]
    assumptions: list[str]


def init_product_db():

    with db.get_connection() as conn:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS product_sessions (
                issue_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                FOREIGN KEY(issue_id) REFERENCES issues(id)
            );

            CREATE TABLE IF NOT EXISTS prd_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                issue_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                content TEXT NOT NULL,
                conflicts TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(issue_id, version),
                FOREIGN KEY(issue_id) REFERENCES issues(id)
            );

            CREATE TABLE IF NOT EXISTS prd_approvals (
                issue_id TEXT NOT NULL,
                version INTEGER NOT NULL,
                approved_by TEXT NOT NULL,
                resolution TEXT NOT NULL,
                approved_at TEXT NOT NULL,
                PRIMARY KEY(issue_id, version),
                FOREIGN KEY(issue_id, version)
                    REFERENCES prd_versions(issue_id, version)
            );

            CREATE TABLE IF NOT EXISTS engineering_tickets (
                id TEXT PRIMARY KEY,
                issue_id TEXT NOT NULL,
                prd_version INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                acceptance_criteria TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                FOREIGN KEY(issue_id, prd_version)
                    REFERENCES prd_versions(issue_id, version)
            );
        """)


def product_enabled(issue_id):

    with db.get_connection() as conn:

        table = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            AND name = 'product_sessions'
        """).fetchone()

        if table is None:
            return False

        row = conn.execute("""
            SELECT issue_id FROM product_sessions
            WHERE issue_id = ?
        """, (issue_id,)).fetchone()

        return row is not None


def require_product(issue_id):

    issue = db.get_issue(issue_id)

    if issue is None:
        raise ValueError("Issue not found")

    if issue["classification"] not in PRODUCT_TYPES:
        raise PermissionError(
            "Product workflow requires a feature "
            "or enhancement classification"
        )

    return issue


def prepare_product(issue_id):

    require_product(issue_id)

    init_product_db()

    with db.get_connection() as conn:

        conn.execute("""
            INSERT OR IGNORE INTO product_sessions
            VALUES (?, ?)
        """, (
            issue_id,
            db.timestamp()
        ))

    db.add_audit_log(
        issue_id,
        "human",
        "product_workflow_enabled",
        ""
    )


def require_product_session(issue_id):

    require_product(issue_id)

    if not product_enabled(issue_id):
        raise PermissionError(
            "Product workflow is not enabled"
        )


def decode_version(row):

    result = dict(row)

    result["content"] = json.loads(
        result["content"]
    )

    result["conflicts"] = json.loads(
        result["conflicts"]
    )

    return result


def get_versions(issue_id):

    require_product_session(issue_id)

    with db.get_connection() as conn:

        rows = conn.execute("""
            SELECT p.*,
                   a.approved_by,
                   a.approved_at,
                   a.resolution
            FROM prd_versions p
            LEFT JOIN prd_approvals a
            ON p.issue_id = a.issue_id
            AND p.version = a.version
            WHERE p.issue_id = ?
            ORDER BY p.version
        """, (issue_id,)).fetchall()

    return [
        decode_version(row)
        for row in rows
    ]


def get_product_context(issue_id):

    versions = get_versions(issue_id)

    approved = [
        version for version in versions
        if version["approved_by"] is not None
    ]

    return {
        "issue": db.get_issue(issue_id),
        "latest_version": (
            versions[-1] if versions else None
        ),
        "latest_approved_version": (
            approved[-1] if approved else None
        ),
        "version_count": len(versions)
    }


def requirement_map(content):

    return {
        item["key"]: item
        for item in content["requirements"]
    }


def detect_conflicts(reference, proposed):

    old = requirement_map(reference["content"])

    conflicts = []

    for key, requirement in proposed.items():

        if key not in old:
            continue

        previous = old[key]

        if (
            previous["decision"]
            != requirement["decision"]
            or previous["acceptance_criteria"]
            != requirement["acceptance_criteria"]
        ):

            conflicts.append({
                "key": key,
                "reference_version": reference["version"],
                "previous": previous,
                "proposed": requirement,
                "status": "requires_human_review"
            })

    return conflicts


def draft_prd(issue_id, **content):

    require_product_session(issue_id)

    content = PRDArguments.model_validate(
        content
    ).model_dump()

    proposed = requirement_map(content)

    if len(proposed) != len(content["requirements"]):
        raise ValueError("Duplicate requirement keys")

    with db.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT * FROM prd_versions
            WHERE issue_id = ?
            ORDER BY version DESC
            LIMIT 1
        """, (issue_id,)).fetchone()

        previous = (
            decode_version(row) if row else None
        )

        approved_row = conn.execute("""
            SELECT p.* FROM prd_versions p
            JOIN prd_approvals a
            ON p.issue_id = a.issue_id
            AND p.version = a.version
            WHERE p.issue_id = ?
            ORDER BY p.version DESC
            LIMIT 1
        """, (issue_id,)).fetchone()

        approved = (
            decode_version(approved_row)
            if approved_row else None
        )

        conflicts = []

        # Preserve earlier requirements omitted
        # from the new draft.

        if previous:

            merged = requirement_map(
                previous["content"]
            )

            merged.update(proposed)

            proposed = merged

            conflicts.extend(
                detect_conflicts(
                    previous,
                    proposed
                )
            )

        # Preserve approved agreements as a
        # separate reference for future revisions.

        if approved and (
            previous is None
            or approved["version"] != previous["version"]
        ):

            conflicts.extend(
                detect_conflicts(
                    approved,
                    proposed
                )
            )

        content["requirements"] = list(
            proposed.values()
        )

        version = (
            previous["version"] + 1
            if previous else 1
        )

        conn.execute("""
            INSERT INTO prd_versions (
                issue_id,
                version,
                content,
                conflicts,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            issue_id,
            version,
            json.dumps(content),
            json.dumps(conflicts),
            db.timestamp()
        ))

    db.add_audit_log(
        issue_id,
        "AI",
        "prd_version_created",
        json.dumps({
            "version": version,
            "conflicts": len(conflicts)
        })
    )

    status = (
        "stakeholder_review"
        if conflicts else "prd_ready"
    )

    return {
        "stop": True,
        "status": status,
        "reply": (
            f"PRD version {version} created. "
            f"{len(conflicts)} requirement conflicts "
            "require review. Human approval is pending."
        ),
        "version": version,
        "content": content,
        "conflicts": conflicts
    }


def approve_prd(
    issue_id,
    version,
    approved_by,
    resolution="",
    *,
    session_token=None
):

    actor = gov.require_permission(session_token, "approve_prd")

    if approved_by != actor["username"]:
        raise PermissionError(
            "Approver identity must match authenticated user"
        )

    require_product_session(issue_id)

    if not approved_by.strip():
        raise ValueError("Approver is required")

    with db.get_connection() as conn:

        conn.execute("BEGIN IMMEDIATE")

        row = conn.execute("""
            SELECT * FROM prd_versions
            WHERE issue_id = ?
            ORDER BY version DESC
            LIMIT 1
        """, (issue_id,)).fetchone()

        if row is None:
            raise ValueError("No PRD exists")

        document = decode_version(row)

        if document["version"] != version:
            raise PermissionError(
                "Only the latest PRD may be approved"
            )

        if (
            document["conflicts"]
            and not resolution.strip()
        ):
            raise PermissionError(
                "Explicit conflict resolution is required"
            )

        existing = conn.execute("""
            SELECT version FROM prd_approvals
            WHERE issue_id = ? AND version = ?
        """, (
            issue_id,
            version
        )).fetchone()

        if existing:
            raise ValueError(
                "This version is already approved"
            )

        conn.execute("""
            INSERT INTO prd_approvals
            VALUES (?, ?, ?, ?, ?)
        """, (
            issue_id,
            version,
            approved_by,
            resolution,
            db.timestamp()
        ))

        # Generate implementation tickets only
        # after explicit human approval.

        requirements = document[
            "content"
        ]["requirements"]

        for number, item in enumerate(
            requirements, start=1
        ):

            ticket_id = (
                f"{issue_id}-V{version}-T{number:02d}"
            )

            conn.execute("""
                INSERT INTO engineering_tickets (
                    id,
                    issue_id,
                    prd_version,
                    title,
                    description,
                    acceptance_criteria,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ticket_id,
                issue_id,
                version,
                item["key"].replace("_", " ").title(),
                item["decision"],
                json.dumps(
                    item["acceptance_criteria"]
                ),
                db.timestamp()
            ))

        conn.execute("""
            UPDATE issues
            SET status = ?, updated_at = ?
            WHERE id = ?
        """, (
            "prd_approved",
            db.timestamp(),
            issue_id
        ))

    db.add_audit_log(
        issue_id,
        approved_by,
        "prd_approved",
        json.dumps({
            "version": version,
            "resolution": resolution
        })
    )

    return {
        "status": "prd_approved",
        "version": version,
        "tickets_created": len(requirements)
    }


def get_tickets(issue_id):

    require_product_session(issue_id)

    with db.get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM engineering_tickets
            WHERE issue_id = ?
            ORDER BY prd_version, id
        """, (issue_id,)).fetchall()

    tickets = []

    for row in rows:

        ticket = dict(row)

        ticket["acceptance_criteria"] = json.loads(
            ticket["acceptance_criteria"]
        )

        tickets.append(ticket)

    return tickets


def get_product_tools(issue_id):

    issue = db.get_issue(issue_id)

    if not issue:
        return {}

    if issue["classification"] not in PRODUCT_TYPES:
        return {}

    if not product_enabled(issue_id):
        return {}

    return {

        "get_product_context": (
            "Retrieve previous PRD versions and "
            "approved stakeholder agreements.",
            EmptyArguments,
            lambda: get_product_context(issue_id)
        ),

        "draft_prd": (
            "Create a versioned product requirements "
            "document with stable requirement keys, "
            "business objectives, alternatives, "
            "success metrics and acceptance criteria.",
            PRDArguments,
            lambda **args: draft_prd(
                issue_id, **args
            )
        )
    }
