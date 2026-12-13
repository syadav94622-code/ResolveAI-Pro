
import sqlite3

from pathlib import Path
from contextlib import contextmanager

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "business.db"


@contextmanager
def get_connection():

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row

    try:
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def seed_database():

    with get_connection() as conn:

        conn.executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
            id TEXT PRIMARY KEY,
            customer TEXT NOT NULL,
            amount INTEGER NOT NULL CHECK(amount >= 0),
            status TEXT NOT NULL CHECK(
                status IN ('SUCCESS', 'PENDING', 'FAILED')
            )
        );

        CREATE TABLE IF NOT EXISTS agents (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            calls_completed INTEGER NOT NULL,
            successful_calls INTEGER NOT NULL,
            avg_note_time_seconds INTEGER NOT NULL
        );
        """)

        transactions = [
            ("TX001", "Customer A", 600, "SUCCESS"),
            ("TX002", "Customer B", 400, "SUCCESS"),
            ("TX003", "Customer C", 300, "PENDING"),
            ("TX004", "Customer D", 200, "FAILED")
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO transactions
            (id, customer, amount, status)
            VALUES (?, ?, ?, ?)
        """, transactions)

        agents = [
            ("AG001", "Agent A", 50, 32, 120),
            ("AG002", "Agent B", 45, 28, 110),
            ("AG003", "Agent C", 60, 40, 150)
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO agents
            (id, name, calls_completed,
             successful_calls, avg_note_time_seconds)
            VALUES (?, ?, ?, ?, ?)
        """, agents)


def get_transactions():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM transactions ORDER BY id
        """).fetchall()

        return [dict(row) for row in rows]


def get_agents():

    with get_connection() as conn:

        rows = conn.execute("""
            SELECT * FROM agents ORDER BY id
        """).fetchall()

        return [dict(row) for row in rows]


def get_settled_total():

    with get_connection() as conn:

        row = conn.execute("""
            SELECT COALESCE(SUM(amount), 0) AS total
            FROM transactions
            WHERE status = 'SUCCESS'
        """).fetchone()

        return row["total"]


if __name__ == "__main__":

    seed_database()

    print("Business database initialized.")
    print("Database location:", DB_PATH)
    print("Transactions:", len(get_transactions()))
    print("Agents:", len(get_agents()))
    print("Settled collection:", get_settled_total())
