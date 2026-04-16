from src.core.models import Account
from src.services.dynamodb_service import DynamoDBService


def get_balance(account_id: str) -> dict:
    db = DynamoDBService()
    account = db.get_account(account_id)
    return {
        "account_id": account.account_id,
        "owner_name": account.owner_name,
        "balance": str(account.balance),
        "currency": account.currency,
        "account_type": account.account_type,
    }


def get_account_info(account_id: str) -> Account:
    db = DynamoDBService()
    return db.get_account(account_id)
