from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://organizer:organizer@localhost:5432/ai_organizer"
    llm_provider: str = "gemini"
    llm_api_key: str = ""
    llm_model: str = "gemini-2.5-flash"
    frontend_origin: str = "http://localhost:5173"

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")


settings = Settings()
