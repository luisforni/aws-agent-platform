from decimal import Decimal

from src.core.models import Transaction, TransactionType
from src.services.dynamodb_service import DynamoDBService


def get_transactions(account_id: str, days: int = 30) -> list[Transaction]:
    db = DynamoDBService()
    return db.get_transactions(account_id, days=days)


def get_summary(account_id: str, days: int = 30) -> dict:
    transactions = get_transactions(account_id, days=days)

    total_debits = sum(
        t.amount for t in transactions if t.transaction_type == TransactionType.DEBIT
    )
    total_credits = sum(
        t.amount for t in transactions if t.transaction_type == TransactionType.CREDIT
    )

    merchants: dict[str, Decimal] = {}
    for t in transactions:
        if t.merchant and t.transaction_type == TransactionType.DEBIT:
            merchants[t.merchant] = merchants.get(t.merchant, Decimal("0")) + t.amount

    top_merchants = sorted(merchants.items(), key=lambda x: x[1], reverse=True)[:5]

    return {
        "account_id": account_id,
        "period_days": days,
        "transaction_count": len(transactions),
        "total_debits": str(total_debits),
        "total_credits": str(total_credits),
        "net_flow": str(total_credits - total_debits),
        "top_merchants": [{"merchant": m, "amount": str(a)} for m, a in top_merchants],
    }
