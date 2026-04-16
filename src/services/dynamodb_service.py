from datetime import datetime, timezone, timedelta
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

from src.core.config import settings
from src.core.exceptions import AccountNotFoundError, DynamoDBError
from src.core.models import Account, Transaction, TransactionType


class DynamoDBService:
    def __init__(self) -> None:
        kwargs: dict = {"region_name": settings.aws_region}
        if settings.aws_endpoint_url:
            kwargs["endpoint_url"] = settings.aws_endpoint_url

        self._dynamodb = boto3.resource("dynamodb", **kwargs)
        self._accounts = self._dynamodb.Table(settings.accounts_table)
        self._transactions = self._dynamodb.Table(settings.transactions_table)

    def get_account(self, account_id: str) -> Account:
        try:
            response = self._accounts.get_item(Key={"account_id": account_id})
        except Exception as exc:
            raise DynamoDBError(f"Failed to fetch account {account_id}: {exc}") from exc

        item = response.get("Item")
        if not item:
            raise AccountNotFoundError(account_id)

        return Account(
            account_id=item["account_id"],
            owner_name=item["owner_name"],
            balance=Decimal(item["balance"]),
            currency=item.get("currency", "ARS"),
            account_type=item["account_type"],
            is_active=item.get("is_active", True),
            created_at=datetime.fromisoformat(item["created_at"]),
        )

    def get_transactions(self, account_id: str, days: int = 30) -> list[Transaction]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        since_iso = since.isoformat()

        try:
            response = self._transactions.query(
                KeyConditionExpression=Key("account_id").eq(account_id)
                & Key("timestamp").gte(since_iso),
                ScanIndexForward=False,
            )
        except Exception as exc:
            raise DynamoDBError(
                f"Failed to fetch transactions for {account_id}: {exc}"
            ) from exc

        items = response.get("Items", [])
        return [
            Transaction(
                transaction_id=i["transaction_id"],
                account_id=i["account_id"],
                amount=Decimal(i["amount"]),
                transaction_type=TransactionType(i["transaction_type"]),
                description=i["description"],
                timestamp=datetime.fromisoformat(i["timestamp"]),
                merchant=i.get("merchant"),
                location=i.get("location"),
            )
            for i in items
        ]

    def put_account(self, account: Account) -> None:
        try:
            self._accounts.put_item(
                Item={
                    "account_id": account.account_id,
                    "owner_name": account.owner_name,
                    "balance": str(account.balance),
                    "currency": account.currency,
                    "account_type": account.account_type,
                    "is_active": account.is_active,
                    "created_at": account.created_at.isoformat(),
                }
            )
        except Exception as exc:
            raise DynamoDBError(f"Failed to put account {account.account_id}: {exc}") from exc

    def put_transaction(self, transaction: Transaction) -> None:
        try:
            item: dict = {
                "transaction_id": transaction.transaction_id,
                "account_id": transaction.account_id,
                "amount": str(transaction.amount),
                "transaction_type": transaction.transaction_type,
                "description": transaction.description,
                "timestamp": transaction.timestamp.isoformat(),
            }
            if transaction.merchant:
                item["merchant"] = transaction.merchant
            if transaction.location:
                item["location"] = transaction.location

            self._transactions.put_item(Item=item)
        except Exception as exc:
            raise DynamoDBError(
                f"Failed to put transaction {transaction.transaction_id}: {exc}"
            ) from exc
