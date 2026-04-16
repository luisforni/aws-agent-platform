class AgentPlatformError(Exception):
    pass


class AccountNotFoundError(AgentPlatformError):
    def __init__(self, account_id: str) -> None:
        super().__init__(f"Account not found: {account_id}")
        self.account_id = account_id


class InsufficientDataError(AgentPlatformError):
    pass


class AgentRoutingError(AgentPlatformError):
    pass


class AgentExecutionError(AgentPlatformError):
    def __init__(self, agent_name: str, reason: str) -> None:
        super().__init__(f"Agent '{agent_name}' failed: {reason}")
        self.agent_name = agent_name


class MaxRetriesExceededError(AgentPlatformError):
    def __init__(self, agent_name: str, max_retries: int) -> None:
        super().__init__(f"Agent '{agent_name}' exceeded {max_retries} retries")
        self.agent_name = agent_name


class DynamoDBError(AgentPlatformError):
    pass


class SNSError(AgentPlatformError):
    pass


class S3Error(AgentPlatformError):
    pass


class FraudDetectedError(AgentPlatformError):
    def __init__(self, account_id: str, pattern: str) -> None:
        super().__init__(f"Fraud detected on account {account_id}: {pattern}")
        self.account_id = account_id
        self.pattern = pattern
