from openai import OpenAI

from app.core.config import settings


class LLMClientFactory:
    """Builds OpenAI-compatible clients for each supported LLM provider.

    Every provider (Gemini, Groq, OpenRouter, OpenAI, …) exposes an
    OpenAI-compatible REST API, so the same `OpenAI` SDK client works for all
    of them — only the `api_key`, `base_url`, and model name differ.

    Usage:
        client, model = LLMClientFactory.gemini()
        client, model = LLMClientFactory.groq()
        client, model = LLMClientFactory.openrouter()
        client, model = LLMClientFactory.openai()
    """

    @staticmethod
    def gemini() -> tuple[OpenAI, str]:
        """Return a client + model name pre-configured for Google Gemini."""
        client = OpenAI(
            api_key=settings.gemini_api_key,
            base_url=settings.gemini_base_url,
        )
        return client, settings.gemini_model

    @staticmethod
    def groq() -> tuple[OpenAI, str]:
        """Return a client + model name pre-configured for Groq."""
        if not settings.groq_api_key:
            raise ValueError("GROQ_API_KEY is not set in the environment.")
        client = OpenAI(
            api_key=settings.groq_api_key,
            base_url=settings.groq_base_url,
        )
        return client, settings.groq_model

    @staticmethod
    def openrouter() -> tuple[OpenAI, str]:
        """Return a client + model name pre-configured for OpenRouter."""
        if not settings.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY is not set in the environment.")
        client = OpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
        )
        return client, settings.openrouter_model

    @staticmethod
    def openai() -> tuple[OpenAI, str]:
        """Return a client + model name pre-configured for OpenAI.

        Uses the native OpenAI API endpoint (api.openai.com) which fully
        supports structured outputs / ``json_schema`` response format.
        Defaults to ``gpt-4o-mini`` — the most cost-effective model that
        supports structured outputs reliably.
        """
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is not set in the environment.")
        client = OpenAI(api_key=settings.openai_api_key)
        return client, settings.openai_model

