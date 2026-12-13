
import os
import sqlite3
import requests

from collections import deque
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
SANDBOX_DIR = BASE_DIR / "sandbox"
BUSINESS_DB = BASE_DIR / "data" / "business.db"

API_URL = os.getenv(
    "SANDBOX_API_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


ALLOWED_ENDPOINTS = {
    "/health",
    "/dashboard",
    "/collections",
    "/agents",
    "/dialer/config",
    "/policies"
}


ALLOWED_FILES = {
    "collections.py",
    "dialer.py",
    "seed.py",
    "api.py"
}


QUERIES = {

    "transactions":
        "SELECT * FROM transactions ORDER BY id",

    "settled_total":
        """
        SELECT COALESCE(SUM(amount), 0) AS total
        FROM transactions
        WHERE status = 'SUCCESS'
        """,

    "status_summary":
        """
        SELECT status,
               COUNT(*) AS count,
               SUM(amount) AS total
        FROM transactions
        GROUP BY status
        """,

    "agents":
        "SELECT * FROM agents ORDER BY id"
}


def call_api(endpoint):

    if endpoint not in ALLOWED_ENDPOINTS:
        raise PermissionError("Endpoint not permitted")

    with requests.Session() as session:

        session.trust_env = False

        response = session.get(
            API_URL + endpoint,
            timeout=10,
            allow_redirects=False
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"API returned {response.status_code}"
            )

        return response.json()


def query_database(query_name):

    if query_name not in QUERIES:
        raise PermissionError("Query not permitted")

    uri = BUSINESS_DB.resolve().as_uri() + "?mode=ro"

    conn = sqlite3.connect(
        uri,
        uri=True,
        timeout=5
    )

    conn.row_factory = sqlite3.Row

    try:

        conn.execute("PRAGMA query_only = ON")

        rows = conn.execute(
            QUERIES[query_name]
        ).fetchall()

        return [dict(row) for row in rows]

    finally:

        conn.close()


def read_source_code(filename):

    if filename not in ALLOWED_FILES:
        raise PermissionError("File access denied")

    path = (SANDBOX_DIR / filename).resolve()

    if path.parent != SANDBOX_DIR.resolve():
        raise PermissionError("File access denied")

    return {
        "filename": filename,
        "code": path.read_text(
            encoding="utf-8"
        )[:8000]
    }


def read_logs():

    path = SANDBOX_DIR / "application.log"

    if not path.exists():

        return {
            "available": False,
            "message": "Application logs not found"
        }

    with path.open(
        encoding="utf-8",
        errors="replace"
    ) as file:

        lines = list(deque(file, maxlen=30))

    return {
        "available": True,
        "logs": "".join(lines)[-4000:]
    }


def check_dialer(call_time):

    with requests.Session() as session:

        session.trust_env = False

        response = session.post(
            API_URL + "/dialer/check",
            json={"call_time": call_time},
            timeout=10,
            allow_redirects=False
        )

        if response.status_code != 200:
            raise RuntimeError(
                f"Dialer returned {response.status_code}"
            )

        return response.json()
