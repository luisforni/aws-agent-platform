from decimal import Decimal

import boto3
import pytest
from moto import mock_aws

from src.core.config import settings
from src.core.exceptions import AccountNotFoundError
from src.core.models import TransactionType
from src.services.dynamodb_service import DynamoDBService
from src.tools.account_tools import get_balance, get_account_info
from src.tools.transaction_tools import get_transactions, get_summary
from src.tools.fraud_tools import analyze_fraud_patterns, LARGE_TRANSACTION_THRESHOLD


@pytest.fixture
def aws_mock(monkeypatch):
    monkeypatch.setenv("LOCALSTACK_ENDPOINT", "")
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
        yield


@pytest.fixture
def seeded_db(aws_mock, sample_account, sample_transactions):
    service = DynamoDBService()
    service.put_account(sample_account)
    for txn in sample_transactions:
        service.put_transaction(txn)
    return service


def test_get_balance_returns_correct_data(seeded_db, account_id):
    result = get_balance(account_id)

    assert result["account_id"] == account_id
    assert result["owner_name"] == "Juan Pérez"
    assert result["currency"] == "ARS"
    assert result["account_type"] == "checking"


def test_get_account_info_returns_account_object(seeded_db, account_id):
    account = get_account_info(account_id)

    assert account.account_id == account_id
    assert account.balance == Decimal("125000.50")


def test_get_account_raises_when_not_found(aws_mock):
    with pytest.raises(AccountNotFoundError):
        get_account_info("NONEXISTENT01")


def test_get_transactions_returns_list(seeded_db, account_id, sample_transactions):
    transactions = get_transactions(account_id, days=30)

    assert len(transactions) == len(sample_transactions)


def test_get_summary_calculates_totals(seeded_db, account_id, sample_transactions):
    summary = get_summary(account_id, days=30)

    assert summary["account_id"] == account_id
    assert summary["transaction_count"] == len(sample_transactions)
    assert Decimal(summary["total_debits"]) >= Decimal("0")
    assert Decimal(summary["total_credits"]) >= Decimal("0")


def test_analyze_fraud_detects_large_transaction(account_id, large_transaction):
    alerts, risk_score = analyze_fraud_patterns(account_id, [large_transaction])

    patterns = [a.pattern for a in alerts]
    assert "large_transaction" in patterns
    assert risk_score > 0.0


def test_analyze_fraud_no_alerts_on_normal_transactions(account_id, sample_transactions):
    alerts, _ = analyze_fraud_patterns(account_id, sample_transactions)

    large_alerts = [a for a in alerts if a.pattern == "large_transaction"]
    assert not large_alerts


def test_analyze_fraud_risk_score_capped_at_one(account_id, large_transaction):
    transactions = [large_transaction] * 5
    _, risk_score = analyze_fraud_patterns(account_id, transactions)

    assert risk_score <= 1.0


def test_analyze_fraud_empty_transactions_returns_zero_risk(account_id):
    alerts, risk_score = analyze_fraud_patterns(account_id, [])

    assert alerts == []
    assert risk_score == 0.0
