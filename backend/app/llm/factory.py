from app.config import Settings, get_settings, validate_production_settings
from app.llm.base import LLMClient
from app.llm.fake import FakeLLMClient
from app.llm.gemini import GeminiLLMClient


def get_llm_client(settings: Settings | None = None) -> LLMClient:
    cfg = settings or get_settings()
    if cfg.environment == "production":
        validate_production_settings(cfg)
    if cfg.llm_provider == "gemini" and cfg.llm_api_key:
        return GeminiLLMClient(api_key=cfg.llm_api_key, model=cfg.llm_model)
    return FakeLLMClient()
