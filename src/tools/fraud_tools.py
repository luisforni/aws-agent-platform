import uuid
from datetime import datetime, timezone
from decimal import Decimal

from src.core.models import FraudAlert, FraudSeverity, Transaction, TransactionType

LARGE_TRANSACTION_THRESHOLD = Decimal("50000")
HIGH_FREQUENCY_THRESHOLD = 10
DUPLICATE_WINDOW_MINUTES = 5


def analyze_fraud_patterns(
    account_id: str, transactions: list[Transaction]
) -> tuple[list[FraudAlert], float]:
    alerts: list[FraudAlert] = []

    large = _detect_large_transactions(account_id, transactions)
    if large:
        alerts.append(large)

    high_freq = _detect_high_frequency(account_id, transactions)
    if high_freq:
        alerts.append(high_freq)

    duplicates = _detect_duplicates(account_id, transactions)
    if duplicates:
        alerts.append(duplicates)

    risk_score = _calculate_risk_score(alerts)

    return alerts, risk_score


def _detect_large_transactions(
    account_id: str, transactions: list[Transaction]
) -> FraudAlert | None:
    flagged = [
        t for t in transactions
        if t.amount >= LARGE_TRANSACTION_THRESHOLD and t.transaction_type == TransactionType.DEBIT
    ]
    if not flagged:
        return None

    severity = FraudSeverity.CRITICAL if len(flagged) > 2 else FraudSeverity.HIGH
    return FraudAlert(
        alert_id=str(uuid.uuid4()),
        account_id=account_id,
        severity=severity,
        pattern="large_transaction",
        flagged_transaction_ids=[t.transaction_id for t in flagged],
        detected_at=datetime.now(timezone.utc),
        details={"threshold": str(LARGE_TRANSACTION_THRESHOLD), "count": len(flagged)},
    )


def _detect_high_frequency(
    account_id: str, transactions: list[Transaction]
) -> FraudAlert | None:
    if len(transactions) < HIGH_FREQUENCY_THRESHOLD:
        return None

    from collections import Counter
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    last_24h = [t for t in transactions if (now - t.timestamp).total_seconds() <= 86400]

    if len(last_24h) < HIGH_FREQUENCY_THRESHOLD:
        return None

    return FraudAlert(
        alert_id=str(uuid.uuid4()),
        account_id=account_id,
        severity=FraudSeverity.MEDIUM,
        pattern="high_frequency",
        flagged_transaction_ids=[t.transaction_id for t in last_24h],
        detected_at=datetime.now(timezone.utc),
        details={"transactions_in_24h": len(last_24h), "threshold": HIGH_FREQUENCY_THRESHOLD},
    )


def _detect_duplicates(
    account_id: str, transactions: list[Transaction]
) -> FraudAlert | None:
    flagged_ids: list[str] = []
    sorted_txns = sorted(transactions, key=lambda t: t.timestamp)

    for i in range(1, len(sorted_txns)):
        prev = sorted_txns[i - 1]
        curr = sorted_txns[i]
        diff_minutes = (curr.timestamp - prev.timestamp).total_seconds() / 60

        if (
            prev.amount == curr.amount
            and prev.merchant == curr.merchant
            and diff_minutes <= DUPLICATE_WINDOW_MINUTES
        ):
            flagged_ids.extend([prev.transaction_id, curr.transaction_id])

    if not flagged_ids:
        return None

    return FraudAlert(
        alert_id=str(uuid.uuid4()),
        account_id=account_id,
        severity=FraudSeverity.HIGH,
        pattern="duplicate_transaction",
        flagged_transaction_ids=list(set(flagged_ids)),
        detected_at=datetime.now(timezone.utc),
        details={"window_minutes": DUPLICATE_WINDOW_MINUTES},
    )


def _calculate_risk_score(alerts: list[FraudAlert]) -> float:
    if not alerts:
        return 0.0

    severity_weights = {
        FraudSeverity.LOW: 0.1,
        FraudSeverity.MEDIUM: 0.3,
        FraudSeverity.HIGH: 0.6,
        FraudSeverity.CRITICAL: 1.0,
    }

    score = sum(severity_weights[a.severity] for a in alerts)
    return min(score, 1.0)
