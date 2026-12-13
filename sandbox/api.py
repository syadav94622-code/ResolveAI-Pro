
import logging

from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from sandbox.seed import (
    seed_database,
    get_transactions,
    get_agents,
    get_settled_total
)

from sandbox.collections import calculate_collection

from sandbox.dialer import (
    get_dialer_config,
    check_call_permission,
    load_policies
)


LOG_PATH = Path(__file__).parent / "application.log"

logger = logging.getLogger("resolveai.sandbox")
logger.setLevel(logging.INFO)
logger.propagate = False

if not logger.handlers:

    handler = logging.FileHandler(
        LOG_PATH,
        encoding="utf-8"
    )

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )
    )

    logger.addHandler(handler)


@asynccontextmanager
async def lifespan(app: FastAPI):

    seed_database()

    logger.info("Business sandbox started")

    yield

    logger.info("Business sandbox stopped")


app = FastAPI(
    title="ResolveAI Business Sandbox",
    version="1.0.0",
    lifespan=lifespan
)


class CallRequest(BaseModel):

    call_time: str


@app.get("/")
def home():

    return {
        "application": "ResolveAI Business Sandbox",
        "status": "running"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


@app.get("/collections")
def collections():

    transactions = get_transactions()

    logger.info(
        "Retrieved %s transactions",
        len(transactions)
    )

    return {
        "transactions": transactions
    }


@app.get("/dashboard")
def dashboard():

    transactions = get_transactions()

    displayed_total = calculate_collection(
        transactions
    )

    settled_total = get_settled_total()

    logger.info("Dashboard calculation started")

    logger.info(
        "Dashboard collection total: %s",
        displayed_total
    )

    if displayed_total != settled_total:

        logger.warning(
            "Reconciliation discrepancy detected: "
            "displayed=%s settled=%s",
            displayed_total,
            settled_total
        )

    return {
        "total_collection": displayed_total,
        "currency": "INR",
        "transaction_count": len(transactions)
    }


@app.get("/agents")
def agents():

    records = get_agents()

    logger.info(
        "Retrieved productivity data for %s agents",
        len(records)
    )

    return {
        "agents": records
    }


@app.get("/dialer/config")
def dialer_config():

    config = get_dialer_config()

    logger.info("Dialer configuration retrieved")

    return config


@app.post("/dialer/check")
def dialer_check(request: CallRequest):

    try:

        result = check_call_permission(
            request.call_time
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    if result["allowed"]:

        logger.info(
            "Call permitted at %s",
            request.call_time
        )

    else:

        logger.warning(
            "Call blocked at %s by policy %s",
            request.call_time,
            result["policy_id"]
        )

    return result


@app.get("/policies")
def policies():

    return load_policies()
