from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI

from src.core.config import settings


def get_llm() -> BaseChatModel:
    provider = settings.llm_provider
    model = settings.resolved_model
    temperature = settings.llm_temperature

    if provider == "openai":
        return ChatOpenAI(
            model=model,
            temperature=temperature,
            api_key=settings.openai_api_key,
        )

    if provider == "anthropic":
        return ChatAnthropic(
            model=model,
            temperature=temperature,
            api_key=settings.anthropic_api_key,
        )

    if provider == "groq":
        return ChatGroq(
            model=model,
            temperature=temperature,
            api_key=settings.groq_api_key,
        )

    if provider == "ollama":
        return ChatOllama(
            model=model,
            temperature=temperature,
            base_url=settings.ollama_base_url,
        )

    raise ValueError(f"Unsupported LLM provider: {provider}")
