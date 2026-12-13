from collections import Counter
import json

import streamlit as st

from core import database as db
from core import governance as gov

from core.agent import run_agent

from tools import product_tools as product
from tools import engineering_tools as engineering

from product_draft import generate_prd


st.set_page_config(
    page_title="ResolveAI Pro",
    page_icon="R",
    layout="wide",
    initial_sidebar_state="expanded"
)

db.init_db()
gov.init_governance_db()


st.markdown('''
<style>
.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
}
[data-testid="stMetric"] {
    border: 1px solid #334155;
    border-radius: 12px;
    padding: 18px;
}
[data-testid="stSidebar"] {
    border-right: 1px solid #334155;
}
</style>
''', unsafe_allow_html=True)


def display_error(error):

    if isinstance(error, (PermissionError, ValueError)):
        st.error(str(error))
    else:
        st.error(
            "Operation failed: "
            + type(error).__name__
        )


def notify(message):

    st.session_state["flash"] = message
    st.rerun()


def login_page():

    st.title("ResolveAI Pro")

    st.subheader(
        "Autonomous AI Product & Engineering Agent"
    )

    st.caption(
        "Investigate. Resolve. Plan. Govern."
    )

    left, center, right = st.columns([1, 2, 1])

    with center:

        st.markdown("### Secure workspace login")

        with st.form("login_form"):

            username = st.text_input("Username")

            password = st.text_input(
                "Password",
                type="password"
            )

            submitted = st.form_submit_button(
                "Sign in",
                use_container_width=True
            )

        if submitted:

            try:

                st.session_state["token"] = gov.login(
                    username.strip(),
                    password
                )

                st.rerun()

            except PermissionError:

                st.error("Invalid credentials")

            except Exception as error:

                display_error(error)

        st.caption(
            "Use an existing registered account."
        )


def permitted_issues(token, actor):

    gov.require_permission(token, "view")

    issues = db.list_issues()

    if actor["role"] != "stakeholder":
        return issues

    return [
        issue for issue in issues
        if issue["requester"] == actor["username"]
    ]


def choose_issue(issues, key):

    if not issues:

        st.info("No accessible issues found.")
        return None

    labels = {
        issue["id"]:
        issue["id"] + " | " + issue["title"]
        for issue in issues
    }

    return st.selectbox(
        "Select issue",
        options=list(labels),
        format_func=lambda value: labels[value],
        key=key
    )


def show_records(records, empty_message):

    if not records:
        st.info(empty_message)
        return

    st.dataframe(
        records,
        use_container_width=True,
        hide_index=True
    )


def require_staff(token):

    actor = gov.get_actor(token)

    if actor["role"] == "stakeholder":
        raise PermissionError(
            "Operational staff access required"
        )

    return actor


def overview_page(token, actor, issues):

    st.title("Command Center")

    st.caption(
        "Live autonomous product and engineering operations"
    )

    status_counts = Counter(
        issue["status"] for issue in issues
    )

    classification_counts = Counter(
        issue["classification"] for issue in issues
    )

    total_tickets = 0

    if actor["role"] != "stakeholder":

        for issue in issues:

            if product.product_enabled(issue["id"]):

                total_tickets += len(
                    product.get_tickets(issue["id"])
                )

    a, b, c, d = st.columns(4)

    a.metric("Total issues", len(issues))

    b.metric(
        "Awaiting review",
        status_counts.get("awaiting_review", 0)
        + status_counts.get("stakeholder_review", 0)
        + status_counts.get("prd_ready", 0)
    )

    c.metric(
        "Resolved",
        status_counts.get("resolved", 0)
    )

    if actor["role"] != "stakeholder":
        d.metric("Engineering tickets", total_tickets)
    else:
        d.metric(
            "Reopened",
            status_counts.get("reopened", 0)
        )

    st.divider()

    left, right = st.columns(2)

    with left:

        st.subheader("Issue pipeline")

        if status_counts:

            st.bar_chart({
                "Issues": dict(status_counts)
            })

    with right:

        st.subheader("Issue classifications")

        if classification_counts:

            st.bar_chart({
                "Issues": dict(classification_counts)
            })

    st.subheader("Recent issues")

    show_records(
        [
            {
                "Issue": item["id"],
                "Title": item["title"],
                "Classification": item["classification"],
                "Status": item["status"]
            }
            for item in issues[:20]
        ],
        "No issues have been submitted."
    )


def assistant_page(token, actor, issues):

    st.title("AI Assistant")

    st.info(
        "Development sandbox only. "
        "Do not submit real customer records, "
        "credentials or confidential call transcripts."
    )

    with st.form("new_issue"):

        title = st.text_input("Issue title")

        description = st.text_area(
            "Describe the problem or requirement",
            height=150
        )

        submitted = st.form_submit_button(
            "Create issue",
            use_container_width=True
        )

    if submitted:

        try:

            current_actor = gov.require_permission(
                token, "view"
            )

            if not title.strip() or not description.strip():

                st.warning(
                    "Title and description are required."
                )

            else:

                issue_id = db.create_issue(
                    title.strip(),
                    description.strip(),
                    current_actor["username"]
                )

                db.add_audit_log(
                    issue_id,
                    current_actor["username"],
                    "web_issue_created",
                    "Created using authenticated web UI"
                )

                notify("Issue created: " + issue_id)

        except Exception as error:

            display_error(error)

    st.divider()

    st.subheader("Continue an investigation")

    issue_id = choose_issue(
        issues, "assistant_issue"
    )

    if not issue_id:
        return

    gov.require_issue_access(token, issue_id)

    issue = db.get_issue(issue_id)

    st.write("Current status:", issue["status"])

    if actor["role"] == "stakeholder":

        st.info(
            "Your issue is available for staff investigation."
        )

        with st.form("stakeholder_feedback"):

            feedback = st.text_area(
                "Additional information"
            )

            submitted = st.form_submit_button(
                "Submit information"
            )

        if submitted and feedback.strip():

            gov.require_issue_access(token, issue_id)

            db.add_message(
                issue_id,
                "user",
                actor["username"] + ": " + feedback.strip()
            )

            notify("Additional information saved.")

        return

    for message in db.get_messages(issue_id):

        role = message.get("role", "assistant")

        if role not in {"user", "assistant"}:
            continue

        with st.chat_message(role):

            st.text(str(message.get("content", "")))

    if actor["role"] not in {"admin", "engineer"}:

        st.info(
            "Use Product Manager for product workflows. "
            "Technical investigations require an engineer "
            "or administrator."
        )

        return

    if product.product_enabled(issue_id):

        st.info(
            "This issue has an active product workflow. "
            "Continue in Product Manager."
        )

        return

    if issue["status"] in {
        "resolved",
        "awaiting_review",
        "escalated",
        "prd_approved"
    }:

        st.warning(
            "This issue has reached a review or terminal "
            "state. Use Issue Manager or Engineering."
        )

        return

    message = st.chat_input(
        "Add context or respond to ResolveAI"
    )

    start = st.button(
        "Run / resume AI investigation"
    )

    if message or start:

        try:

            gov.require_issue_access(
                token, issue_id, "investigate"
            )

            if message:

                db.add_message(
                    issue_id,
                    "user",
                    message
                )

            with st.spinner(
                "ResolveAI is investigating..."
            ):

                result = run_agent(
                    issue_id,
                    trace=False
                )

            notify(
                "Investigation status: "
                + str(result.get("status", "completed"))
            )

        except Exception as error:

            display_error(error)


def issues_page(token, actor, issues):

    st.title("Issue Manager")

    issue_id = choose_issue(
        issues, "manager_issue"
    )

    if not issue_id:
        return

    data = gov.view_issue(token, issue_id)

    issue = data["issue"]
    ownership = data["ownership"]

    st.subheader(issue["title"])

    a, b, c = st.columns(3)

    a.metric(
        "Classification",
        issue["classification"]
    )

    b.metric("Status", issue["status"])

    c.metric(
        "Owner",
        ownership["owner"]
        if ownership else "Unassigned"
    )

    st.write(issue["description"])

    if ownership and ownership["blocker"]:

        st.warning(
            "Blocker: " + ownership["blocker"]
        )

    if actor["role"] != "stakeholder":

        with st.expander("Classification history"):

            show_records(
                data["decisions"],
                "No decisions recorded."
            )

        with st.expander("Investigation evidence"):

            st.json(
                db.get_evidence(issue_id),
                expanded=False
            )

        with st.expander("Conversation history"):

            st.json(
                db.get_messages(issue_id),
                expanded=False
            )

    permissions = gov.ROLE_PERMISSIONS[
        actor["role"]
    ]

    if "resolve" in permissions:

        with st.form("close_issue"):

            note = st.text_area(
                "Human validation findings"
            )

            confirmed = st.checkbox(
                "I have actually verified the reported "
                "behaviour and any required integration."
            )

            submitted = st.form_submit_button(
                "Validate and close"
            )

        if submitted:

            try:

                if not confirmed:

                    raise ValueError(
                        "Human validation confirmation required"
                    )

                result = gov.validate_and_close(
                    token,
                    issue_id,
                    note
                )

                notify(
                    "Issue status: " + result["status"]
                )

            except Exception as error:

                display_error(error)

    if issue["status"] == "resolved":

        with st.form("reopen_issue"):

            reason = st.text_area("Reason for reopening")

            submitted = st.form_submit_button(
                "Reopen issue"
            )

        if submitted:

            try:

                gov.reopen_issue(
                    token, issue_id, reason
                )

                notify("Issue reopened.")

            except Exception as error:

                display_error(error)


def engineering_page(token, actor, issues):

    require_staff(token)

    st.title("Engineering Workspace")

    bugs = [
        issue for issue in issues
        if issue["classification"] == "bug"
    ]

    issue_id = choose_issue(
        bugs, "engineering_issue"
    )

    if not issue_id:
        return

    gov.require_issue_access(token, issue_id)

    issue = db.get_issue(issue_id)

    st.write("Status:", issue["status"])

    st.write(
        "Repair attempts:",
        issue.get("fix_attempts", 0)
    )

    st.warning(
        "Repairs are restricted to local sandbox "
        "workspaces. No production deployment or "
        "automatic merge is performed."
    )

    exists = engineering.workspace_exists(
        issue_id
    )

    if exists:

        try:

            st.subheader("Repair workspace state")

            st.json(
                engineering.inspect_repair(issue_id),
                expanded=False
            )

            diff = engineering.get_diff(issue_id)

            if diff:

                st.subheader("Proposed patch")

                st.code(str(diff), language="diff")

        except Exception as error:

            display_error(error)

    else:

        st.info("No repair workspace prepared.")

    if actor["role"] not in {"admin", "engineer"}:
        return

    if issue["status"] in {
        "awaiting_review",
        "escalated",
        "resolved",
        "reopened"
    }:

        st.info(
            "Existing terminal or reopened repair "
            "requires human review before another repair."
        )

        return

    simulate_failure = st.checkbox(
        "Simulate an unavailable external dependency",
        disabled=exists
    )

    if st.button("Start / resume autonomous repair"):

        try:

            gov.require_issue_access(
                token, issue_id, "investigate"
            )

            if not exists:

                engineering.prepare_workspace(
                    issue_id,
                    force_failure=simulate_failure
                )

            db.add_message(
                issue_id,
                "user",
                "Investigate the prepared repair workspace. "
                "Propose a safe patch, run tests and create "
                "a review request or escalate on failure."
            )

            with st.spinner(
                "Running autonomous repair workflow..."
            ):

                result = run_agent(
                    issue_id,
                    trace=False
                )

            notify(
                "Repair workflow: "
                + str(result.get("status", "completed"))
            )

        except Exception as error:

            display_error(error)


def product_page(token, actor, issues):

    require_staff(token)

    st.title("Product Management")

    candidates = [
        issue for issue in issues
        if issue["classification"] in {
            "feature", "enhancement"
        }
    ]

    issue_id = choose_issue(
        candidates, "product_issue"
    )

    if not issue_id:
        return

    gov.require_issue_access(token, issue_id)

    enabled = product.product_enabled(issue_id)

    can_manage = actor["role"] in {
        "admin", "product_manager"
    }

    if not enabled:

        if can_manage and st.button(
            "Initialize product workflow"
        ):

            try:

                gov.require_issue_access(
                    token, issue_id, "approve_prd"
                )

                product.prepare_product(issue_id)

                notify("Product workflow initialized.")

            except Exception as error:

                display_error(error)

        return

    versions = product.get_versions(issue_id)

    if versions:

        latest = versions[-1]

        a, b, c = st.columns(3)

        a.metric("PRD versions", len(versions))

        b.metric(
            "Latest version", latest["version"]
        )

        c.metric(
            "Conflicts", len(latest["conflicts"])
        )

        selected = st.selectbox(
            "View PRD version",
            options=[
                version["version"]
                for version in reversed(versions)
            ]
        )

        version = next(
            item for item in versions
            if item["version"] == selected
        )

        content = version["content"]

        st.subheader(content["title"])

        st.markdown("**Problem statement**")
        st.write(content["problem_statement"])

        st.markdown("**Proposed solution**")
        st.write(content["proposed_solution"])

        st.subheader("Requirements")

        for requirement in content["requirements"]:

            with st.expander(
                requirement["key"].replace("_", " ").title()
            ):

                st.write(requirement["decision"])

                st.markdown("**Acceptance criteria**")

                for criterion in requirement[
                    "acceptance_criteria"
                ]:

                    st.write("- " + criterion)

        with st.expander("Complete PRD"):

            st.json(content, expanded=False)

        if version["conflicts"]:

            st.warning(
                "Conflicting requirements detected."
            )

            st.json(
                version["conflicts"],
                expanded=False
            )

        st.write(
            "Approved by:",
            version.get("approved_by")
            or "Pending approval"
        )

    else:

        st.info("No PRD has been drafted.")

    if can_manage:

        st.divider()

        with st.form("draft_prd"):

            feedback = st.text_area(
                "Stakeholder requirements or revision feedback",
                height=160
            )

            submitted = st.form_submit_button(
                "Generate PRD revision"
                if versions else "Generate initial PRD"
            )

        if submitted:

            try:

                gov.require_issue_access(
                    token, issue_id, "approve_prd"
                )

                if feedback.strip():

                    db.add_message(
                        issue_id,
                        "user",
                        "Stakeholder "
                        + actor["username"]
                        + ": "
                        + feedback.strip()
                    )

                if versions and not feedback.strip():

                    raise ValueError(
                        "Revision feedback is required"
                    )

                previous_count = len(versions)

                with st.spinner(
                    "Generating and validating PRD..."
                ):

                    generate_prd(
                        issue_id,
                        revise=bool(versions)
                    )

                current = product.get_versions(issue_id)

                if len(current) > previous_count:

                    notify(
                        "PRD version "
                        + str(current[-1]["version"])
                        + " generated."
                    )

                else:

                    st.error(
                        "No valid new PRD was generated. "
                        "Previous versions remain available."
                    )

            except Exception as error:

                display_error(error)

        if versions and not latest.get("approved_by"):

            st.subheader("Human approval")

            number = latest["version"]

            with st.form("approve_prd"):

                st.warning(
                    "Review the latest PRD content before "
                    "approval. A rationale does not "
                    "rewrite conflicting requirements."
                )

                rationale = st.text_area(
                    "Conflict resolution / approval rationale"
                )

                reviewed = st.checkbox(
                    "I reviewed the latest PRD and "
                    "its final requirements."
                )

                confirmation = st.text_input(
                    f"Type APPROVE {number}"
                )

                submitted = st.form_submit_button(
                    "Approve latest PRD"
                )

            if submitted:

                try:

                    gov.require_issue_access(
                        token, issue_id, "approve_prd"
                    )

                    if not reviewed:

                        raise ValueError(
                            "Review confirmation required"
                        )

                    if confirmation != f"APPROVE {number}":

                        raise ValueError(
                            "Confirmation text does not match"
                        )

                    result = product.approve_prd(
                        issue_id,
                        number,
                        actor["username"],
                        rationale,
                        session_token=token
                    )

                    notify(
                        "PRD approved. Tickets created: "
                        + str(result["tickets_created"])
                    )

                except Exception as error:

                    display_error(error)

    st.divider()

    st.subheader("Engineering tickets")

    show_records(
        product.get_tickets(issue_id),
        "No approved engineering tickets."
    )


def governance_page(token, actor, issues):

    require_staff(token)

    st.title("Governance & Ownership")

    permissions = gov.ROLE_PERMISSIONS[
        actor["role"]
    ]

    if "manage_users" in permissions:

        with st.expander("Create user account"):

            with st.form("create_user"):

                username = st.text_input("New username")

                role = st.selectbox(
                    "Role",
                    options=list(gov.ROLE_PERMISSIONS)
                )

                password = st.text_input(
                    "New password",
                    type="password"
                )

                submitted = st.form_submit_button(
                    "Create account"
                )

            if submitted:

                try:

                    gov.create_user(
                        token,
                        username.strip(),
                        password,
                        role
                    )

                    notify("User account created.")

                except Exception as error:

                    display_error(error)

    issue_id = choose_issue(
        issues, "governance_issue"
    )

    if not issue_id:
        return

    gov.require_issue_access(token, issue_id)

    ownership = gov.get_ownership(issue_id)

    st.json(ownership or {
        "owner": None,
        "blocker": None
    })

    if "assign" in permissions:

        with st.form("assign_owner"):

            owner = st.text_input("Owner username")

            submitted = st.form_submit_button(
                "Assign owner"
            )

        if submitted:

            try:

                gov.assign_issue(
                    token,
                    issue_id,
                    owner.strip()
                )

                notify("Issue owner assigned.")

            except Exception as error:

                display_error(error)

    if "block" in permissions:

        with st.form("update_blocker"):

            blocker = st.text_area(
                "Blocker (leave blank to clear)"
            )

            submitted = st.form_submit_button(
                "Update blocker"
            )

        if submitted:

            try:

                gov.set_blocker(
                    token, issue_id, blocker
                )

                notify("Blocker updated.")

            except Exception as error:

                display_error(error)


def followups_page(token):

    gov.require_permission(token, "followups")

    st.title("Follow-up Center")

    st.caption(
        "Refresh to detect pending actions from "
        "current issue states."
    )

    if st.button("Scan follow-ups"):

        try:

            st.session_state["followup_results"] = (
                gov.scan_followups(token)
            )

        except Exception as error:

            display_error(error)

    rows = st.session_state.get(
        "followup_results", []
    )

    if rows:

        a, b = st.columns(2)

        a.metric("Pending", len(rows))

        b.metric(
            "Overdue",
            sum(
                bool(row["overdue"])
                for row in rows
            )
        )

        show_records(rows, "No pending actions.")

    else:

        st.info(
            "Run a scan to retrieve pending actions."
        )


def memory_page(token, actor):

    require_staff(token)

    st.title("Verified Knowledge Base")

    query = st.text_input(
        "Search verified historical lessons"
    )

    if query.strip():

        lessons = gov.search_lessons(query)

        if not lessons:

            st.info("No matching verified lessons.")

        for lesson in lessons:

            with st.container(border=True):

                st.subheader(lesson["title"])

                st.write(lesson["content"])

                st.caption(
                    "Verified by: "
                    + lesson["verified_by"]
                )

                st.write(
                    "Evidence IDs:",
                    lesson["evidence_ids"]
                )

                st.caption(
                    "Source issue: " + lesson["issue_id"]
                )


def audit_page(token, actor, issues):

    require_staff(token)

    st.title("Audit Trail")

    issue_id = choose_issue(
        issues, "audit_issue"
    )

    if not issue_id:
        return

    gov.require_issue_access(token, issue_id)

    show_records(
        db.get_audit_logs(issue_id),
        "No audit records found."
    )


def main():

    token = st.session_state.get("token")

    if not token:

        login_page()
        return

    try:

        actor = gov.get_actor(token)

    except PermissionError:

        st.session_state.clear()

        st.warning(
            "Your session expired. Please sign in again."
        )

        login_page()

        return

    issues = permitted_issues(token, actor)

    pages = [
        "Overview",
        "AI Assistant",
        "Issue Manager"
    ]

    if actor["role"] != "stakeholder":

        pages += [
            "Engineering",
            "Product Manager",
            "Governance",
            "Knowledge Base",
            "Audit Logs"
        ]

    if "followups" in gov.ROLE_PERMISSIONS[
        actor["role"]
    ]:

        pages.append("Follow-ups")

    with st.sidebar:

        st.title("ResolveAI Pro")

        st.caption("Enterprise AI Workspace")

        st.divider()

        st.write("Signed in as")

        st.subheader(actor["username"])

        st.caption(
            actor["role"].replace("_", " ").title()
        )

        page = st.radio(
            "Navigation",
            options=pages
        )

        st.divider()

        if st.button(
            "Sign out",
            use_container_width=True
        ):

            gov.logout(token)

            st.session_state.clear()

            st.rerun()

        st.caption(
            "Development sandbox | Human oversight enabled"
        )

    flash = st.session_state.pop(
        "flash", None
    )

    if flash:
        st.success(flash)

    try:

        if page == "Overview":

            overview_page(token, actor, issues)

        elif page == "AI Assistant":

            assistant_page(token, actor, issues)

        elif page == "Issue Manager":

            issues_page(token, actor, issues)

        elif page == "Engineering":

            engineering_page(token, actor, issues)

        elif page == "Product Manager":

            product_page(token, actor, issues)

        elif page == "Governance":

            governance_page(token, actor, issues)

        elif page == "Follow-ups":

            followups_page(token)

        elif page == "Knowledge Base":

            memory_page(token, actor)

        elif page == "Audit Logs":

            audit_page(token, actor, issues)

    except Exception as error:

        display_error(error)


if __name__ == "__main__":
    main()
