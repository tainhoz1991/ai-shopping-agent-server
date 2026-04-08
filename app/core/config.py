from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    walmart_consumer_id: str
    walmart_key_version: str = "1"
    walmart_private_key_path: str = "id_rsa"

    # Gemini LLM
    gemini_api_key: str
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_model: str = "gemini-2.0-flash"

    # Groq LLM (optional)
    groq_api_key: str | None = None
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "llama-3.3-70b-versatile"

    # OpenRouter LLM (optional)
    openrouter_api_key: str | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "google/gemini-2.0-flash-001"

    # OpenAI (optional)
    openai_api_key: str | None = None
    openai_model: str = "gpt-4o-mini"


# Singleton — import `settings` wherever config values are needed.
# pydantic-settings populates all fields from the .env file at runtime,
# so the IDE warning about unfilled parameters is a false positive.
settings = Settings()  # type: ignore[call-arg]
