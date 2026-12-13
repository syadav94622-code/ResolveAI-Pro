
def calculate_collection(transactions):

    total = sum(
        transaction["amount"]
        for transaction in transactions
        if transaction["status"] != "FAILED"
    )

    return total
