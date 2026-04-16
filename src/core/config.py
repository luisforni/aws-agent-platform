from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    llm_provider: Literal["openai", "anthropic", "groq", "ollama"] = "openai"
    llm_model: str = ""
    llm_temperature: float = 0.0

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    groq_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"

    aws_region: str = "us-east-1"
    aws_access_key_id: str = "test"
    aws_secret_access_key: str = "test"

    localstack_endpoint: str | None = None

    accounts_table: str = "banking-accounts"
    transactions_table: str = "banking-transactions"

    fraud_alerts_topic_arn: str = ""

    audit_logs_bucket: str = "banking-audit-logs"

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    environment: Literal["local", "staging", "production"] = "local"

    @property
    def is_local(self) -> bool:
        return self.environment == "local"

    @property
    def aws_endpoint_url(self) -> str | None:
        if not self.is_local or not self.localstack_endpoint:
            return None
        return self.localstack_endpoint

    @property
    def resolved_model(self) -> str:
        if self.llm_model:
            return self.llm_model
        defaults = {
            "openai": "gpt-4o",
            "anthropic": "claude-sonnet-4-6",
            "groq": "llama-3.3-70b-versatile",
            "ollama": "llama3.2",
        }
        return defaults[self.llm_provider]


settings = Settings()
