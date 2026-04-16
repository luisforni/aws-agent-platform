from unittest.mock import patch

import pytest


def test_factory_returns_openai(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    with patch("src.core.llm_factory.settings") as mock_settings:
        mock_settings.llm_provider = "openai"
        mock_settings.resolved_model = "gpt-4o"
        mock_settings.llm_temperature = 0.0
        mock_settings.openai_api_key = "sk-test"

        with patch("src.core.llm_factory.ChatOpenAI") as mock_cls:
            from src.core.llm_factory import get_llm
            get_llm()
            mock_cls.assert_called_once_with(
                model="gpt-4o", temperature=0.0, api_key="sk-test"
            )


def test_factory_returns_anthropic():
    with patch("src.core.llm_factory.settings") as mock_settings:
        mock_settings.llm_provider = "anthropic"
        mock_settings.resolved_model = "claude-sonnet-4-6"
        mock_settings.llm_temperature = 0.0
        mock_settings.anthropic_api_key = "sk-ant-test"

        with patch("src.core.llm_factory.ChatAnthropic") as mock_cls:
            from src.core.llm_factory import get_llm
            get_llm()
            mock_cls.assert_called_once_with(
                model="claude-sonnet-4-6", temperature=0.0, api_key="sk-ant-test"
            )


def test_factory_returns_groq():
    with patch("src.core.llm_factory.settings") as mock_settings:
        mock_settings.llm_provider = "groq"
        mock_settings.resolved_model = "llama-3.3-70b-versatile"
        mock_settings.llm_temperature = 0.0
        mock_settings.groq_api_key = "gsk-test"

        with patch("src.core.llm_factory.ChatGroq") as mock_cls:
            from src.core.llm_factory import get_llm
            get_llm()
            mock_cls.assert_called_once_with(
                model="llama-3.3-70b-versatile", temperature=0.0, api_key="gsk-test"
            )


def test_factory_returns_ollama():
    with patch("src.core.llm_factory.settings") as mock_settings:
        mock_settings.llm_provider = "ollama"
        mock_settings.resolved_model = "llama3.2"
        mock_settings.llm_temperature = 0.0
        mock_settings.ollama_base_url = "http://localhost:11434"

        with patch("src.core.llm_factory.ChatOllama") as mock_cls:
            from src.core.llm_factory import get_llm
            get_llm()
            mock_cls.assert_called_once_with(
                model="llama3.2",
                temperature=0.0,
                base_url="http://localhost:11434",
            )


def test_factory_raises_on_unknown_provider():
    with patch("src.core.llm_factory.settings") as mock_settings:
        mock_settings.llm_provider = "unknown_provider"
        mock_settings.resolved_model = "some-model"
        mock_settings.llm_temperature = 0.0

        from src.core.llm_factory import get_llm
        with pytest.raises(ValueError, match="Unsupported LLM provider"):
            get_llm()


def test_config_resolved_model_defaults():
    with patch("src.core.llm_factory.settings") as mock_settings:
        mock_settings.llm_provider = "openai"
        mock_settings.llm_model = ""

        from src.core.config import Settings
        s = Settings(llm_provider="openai", llm_model="")
        assert s.resolved_model == "gpt-4o"

        s = Settings(llm_provider="anthropic", llm_model="")
        assert s.resolved_model == "claude-sonnet-4-6"

        s = Settings(llm_provider="groq", llm_model="")
        assert s.resolved_model == "llama-3.3-70b-versatile"

        s = Settings(llm_provider="ollama", llm_model="")
        assert s.resolved_model == "llama3.2"


def test_config_resolved_model_respects_override():
    from src.core.config import Settings
    s = Settings(llm_provider="openai", llm_model="gpt-4o-mini")
    assert s.resolved_model == "gpt-4o-mini"
