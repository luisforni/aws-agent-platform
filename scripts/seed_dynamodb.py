import os
import sys
import uuid
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import boto3

ENDPOINT = os.getenv("LOCALSTACK_ENDPOINT", "http://localhost:4566")
REGION = "us-east-1"
ACCOUNTS_TABLE = os.getenv("ACCOUNTS_TABLE", "banking-accounts")
TRANSACTIONS_TABLE = os.getenv("TRANSACTIONS_TABLE", "banking-transactions")

dynamodb = boto3.resource(
    "dynamodb",
    region_name=REGION,
    endpoint_url=ENDPOINT,
    aws_access_key_id="test",
    aws_secret_access_key="test",
)

client = boto3.client(
    "dynamodb",
    region_name=REGION,
    endpoint_url=ENDPOINT,
    aws_access_key_id="test",
    aws_secret_access_key="test",
)


def create_tables():
    existing = client.list_tables()["TableNames"]

    if ACCOUNTS_TABLE not in existing:
        client.create_table(
            TableName=ACCOUNTS_TABLE,
            KeySchema=[{"AttributeName": "account_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "account_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        print(f"Created table: {ACCOUNTS_TABLE}")

    if TRANSACTIONS_TABLE not in existing:
        client.create_table(
            TableName=TRANSACTIONS_TABLE,
            KeySchema=[
                {"AttributeName": "account_id", "KeyType": "HASH"},
                {"AttributeName": "timestamp", "KeyType": "RANGE"},
            ],
            AttributeDefinitions=[
                {"AttributeName": "account_id", "AttributeType": "S"},
                {"AttributeName": "timestamp", "AttributeType": "S"},
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        print(f"Created table: {TRANSACTIONS_TABLE}")


def seed_accounts():
    table = dynamodb.Table(ACCOUNTS_TABLE)

    accounts = [
        {
            "account_id": "ACC001TEST",
            "owner_name": "Juan Pérez",
            "balance": "125000.50",
            "currency": "ARS",
            "account_type": "checking",
            "is_active": True,
            "created_at": "2023-01-15T00:00:00+00:00",
        },
        {
            "account_id": "ACC002TEST",
            "owner_name": "María González",
            "balance": "45200.00",
            "currency": "ARS",
            "account_type": "savings",
            "is_active": True,
            "created_at": "2022-06-01T00:00:00+00:00",
        },
        {
            "account_id": "ACC003TEST",
            "owner_name": "Carlos López",
            "balance": "8750.25",
            "currency": "ARS",
            "account_type": "checking",
            "is_active": True,
            "created_at": "2024-03-10T00:00:00+00:00",
        },
    ]

    for account in accounts:
        table.put_item(Item=account)
        print(f"Seeded account: {account['account_id']} ({account['owner_name']})")


def seed_transactions():
    table = dynamodb.Table(TRANSACTIONS_TABLE)
    now = datetime.now(timezone.utc)

    transactions = [
        ("ACC001TEST", "1500.00", "debit", "Supermercado", "Carrefour", "Buenos Aires", 1),
        ("ACC001TEST", "5000.00", "debit", "Transferencia", None, None, 3),
        ("ACC001TEST", "50000.00", "credit", "Acreditación sueldo", "Empresa SA", None, 5),
        ("ACC001TEST", "2300.75", "debit", "Combustible", "YPF", "Rosario", 7),
        ("ACC001TEST", "800.00", "debit", "Restaurante", "La Parrilla", "Buenos Aires", 10),
        ("ACC001TEST", "75500.00", "debit", "Transferencia grande", "Banco", None, 12),
        ("ACC002TEST", "30000.00", "credit", "Acreditación sueldo", "Empresa SRL", None, 2),
        ("ACC002TEST", "1200.00", "debit", "Farmacia", "Farmacity", "Córdoba", 4),
        ("ACC002TEST", "950.50", "debit", "Supermercado", "Disco", "Córdoba", 6),
        ("ACC003TEST", "15000.00", "credit", "Transferencia recibida", None, None, 1),
        ("ACC003TEST", "500.00", "debit", "Cafetería", "Café Martínez", "CABA", 2),
    ]

    for account_id, amount, txn_type, description, merchant, location, days_ago in transactions:
        ts = now - timedelta(days=days_ago)
        item = {
            "transaction_id": str(uuid.uuid4()),
            "account_id": account_id,
            "amount": amount,
            "transaction_type": txn_type,
            "description": description,
            "timestamp": ts.isoformat(),
        }
        if merchant:
            item["merchant"] = merchant
        if location:
            item["location"] = location

        table.put_item(Item=item)
        print(f"Seeded transaction: {account_id} | {txn_type} | {amount} | {description}")


def main():
    print(f"Connecting to LocalStack at {ENDPOINT}...")
    create_tables()
    seed_accounts()
    seed_transactions()
    print("\nSeed complete.")


if __name__ == "__main__":
    main()
