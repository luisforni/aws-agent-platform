import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

import boto3
import pytest
from moto import mock_aws

from src.core.config import settings
from src.core.models import (
    Account,
    AgentName,
    FraudAlert,
    FraudSeverity,
    IntentType,
    Transaction,
    TransactionType,
)


@pytest.fixture(autouse=True)
def override_env(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.setenv("LOCALSTACK_ENDPOINT", "")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("LLM_PROVIDER", "openai")


@pytest.fixture
def account_id():
    return "ACC001TEST"


@pytest.fixture
def session_id():
    return str(uuid.uuid4())


@pytest.fixture
def sample_account(account_id):
    return Account(
        account_id=account_id,
        owner_name="Juan Pérez",
        balance=Decimal("125000.50"),
        currency="ARS",
        account_type="checking",
        is_active=True,
        created_at=datetime(2023, 1, 15, tzinfo=timezone.utc),
    )


@pytest.fixture
def sample_transactions(account_id):
    now = datetime.now(timezone.utc)
    return [
        Transaction(
            transaction_id=f"TXN{i:04d}",
            account_id=account_id,
            amount=Decimal(str(1000 * (i + 1))),
            transaction_type=TransactionType.DEBIT if i % 2 == 0 else TransactionType.CREDIT,
            description=f"Transaction {i}",
            timestamp=now - timedelta(hours=i * 2),
            merchant=f"Merchant{i % 3}",
            location="Buenos Aires",
        )
        for i in range(5)
    ]


@pytest.fixture
def large_transaction(account_id):
    return Transaction(
        transaction_id="TXN_LARGE",
        account_id=account_id,
        amount=Decimal("75000.00"),
        transaction_type=TransactionType.DEBIT,
        description="Large withdrawal",
        timestamp=datetime.now(timezone.utc),
        merchant="ATM",
        location="Rosario",
    )


@pytest.fixture
def sample_fraud_alert(account_id):
    return FraudAlert(
        alert_id=str(uuid.uuid4()),
        account_id=account_id,
        severity=FraudSeverity.HIGH,
        pattern="large_transaction",
        flagged_transaction_ids=["TXN_LARGE"],
        detected_at=datetime.now(timezone.utc),
        details={"threshold": "50000", "count": 1},
    )


@pytest.fixture
def mock_llm():
    """Generic mock LLM returned by get_llm(). Override .invoke return_value per test."""
    with patch("src.core.llm_factory.get_llm") as mock_factory:
        mock_instance = MagicMock()
        mock_factory.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_llm_balance():
    with patch("src.agents.balance_agent.get_llm") as mock_factory:
        mock_instance = MagicMock()
        mock_instance.invoke.return_value = MagicMock(
            content="Your current balance is $125,000.50 ARS."
        )
        mock_factory.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_llm_transaction():
    with patch("src.agents.transaction_agent.get_llm") as mock_factory:
        mock_instance = MagicMock()
        mock_instance.invoke.return_value = MagicMock(
            content="In the last 30 days you had 5 transactions."
        )
        mock_factory.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_llm_fraud():
    with patch("src.agents.fraud_agent.get_llm") as mock_factory:
        mock_instance = MagicMock()
        mock_instance.invoke.return_value = MagicMock(
            content="Suspicious activity detected on your account."
        )
        mock_factory.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def mock_llm_supervisor():
    with patch("src.agents.supervisor.get_llm") as mock_factory:
        mock_instance = MagicMock()
        mock_factory.return_value = mock_instance
        yield mock_instance


@pytest.fixture
def aws_credentials(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def dynamodb_tables(aws_credentials):
    with mock_aws():
        client = boto3.client("dynamodb", region_name="us-east-1")

        client.create_table(
            TableName=settings.accounts_table,
            KeySchema=[{"AttributeName": "account_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "account_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )

        client.create_table(
            TableName=settings.transactions_table,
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

        yield boto3.resource("dynamodb", region_name="us-east-1")


@pytest.fixture
def sns_topic(aws_credentials):
    with mock_aws():
        client = boto3.client("sns", region_name="us-east-1")
        response = client.create_topic(Name="fraud-alerts")
        yield response["TopicArn"]


@pytest.fixture
def s3_bucket(aws_credentials):
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=settings.audit_logs_bucket)
        yield settings.audit_logs_bucket
