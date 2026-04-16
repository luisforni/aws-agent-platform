from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class IntentType(StrEnum):
    BALANCE = "balance"
    TRANSACTIONS = "transactions"
    FRAUD_ALERT = "fraud_alert"
    UNKNOWN = "unknown"


class TransactionType(StrEnum):
    DEBIT = "debit"
    CREDIT = "credit"


class FraudSeverity(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class AgentName(StrEnum):
    SUPERVISOR = "supervisor"
    BALANCE = "balance_agent"
    TRANSACTION = "transaction_agent"
    FRAUD = "fraud_agent"


class Account(BaseModel):
    account_id: str
    owner_name: str
    balance: Decimal
    currency: str = "ARS"
    account_type: str
    is_active: bool = True
    created_at: datetime


class Transaction(BaseModel):
    transaction_id: str
    account_id: str
    amount: Decimal
    transaction_type: TransactionType
    description: str
    timestamp: datetime
    merchant: str | None = None
    location: str | None = None


class FraudAlert(BaseModel):
    alert_id: str
    account_id: str
    severity: FraudSeverity
    pattern: str
    flagged_transaction_ids: list[str]
    detected_at: datetime
    details: dict[str, Any] = Field(default_factory=dict)


class AgentRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    account_id: str = Field(..., pattern=r"^[A-Z0-9]{8,20}$")
    session_id: str | None = None


class BalanceResponse(BaseModel):
    account_id: str
    owner_name: str
    balance: Decimal
    currency: str
    account_type: str


class TransactionSummary(BaseModel):
    account_id: str
    period_days: int
    total_debits: Decimal
    total_credits: Decimal
    net_flow: Decimal
    transaction_count: int
    transactions: list[Transaction]


class FraudAnalysisResponse(BaseModel):
    account_id: str
    has_alerts: bool
    alerts: list[FraudAlert]
    risk_score: float = Field(ge=0.0, le=1.0)


class AgentResponse(BaseModel):
    session_id: str
    intent: IntentType
    answer: str
    data: BalanceResponse | TransactionSummary | FraudAnalysisResponse | None = None
    agent_used: AgentName
    execution_time_ms: int
