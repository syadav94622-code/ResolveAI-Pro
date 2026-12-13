
from sandbox.collections import calculate_collection


def test_successful_transactions():

    transactions = [
        {"amount": 600, "status": "SUCCESS"},
        {"amount": 400, "status": "SUCCESS"}
    ]

    assert calculate_collection(transactions) == 1000


def test_failed_transactions_excluded():

    transactions = [
        {"amount": 600, "status": "SUCCESS"},
        {"amount": 200, "status": "FAILED"}
    ]

    assert calculate_collection(transactions) == 600


def test_pending_transactions_excluded():

    transactions = [
        {"amount": 600, "status": "SUCCESS"},
        {"amount": 400, "status": "SUCCESS"},
        {"amount": 300, "status": "PENDING"},
        {"amount": 200, "status": "FAILED"}
    ]

    assert calculate_collection(transactions) == 1000


def test_empty_transactions():

    assert calculate_collection([]) == 0
