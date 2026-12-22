from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    app_name: str = "CarePilot API"
    api_prefix: str = "/api/v1"
    database_url: str = "mysql+pymysql://app:change-me-too@localhost:3306/healthcare_marketing"
    redis_url: str = "redis://localhost:6379/0"
    qdrant_url: str = "http://localhost:6333"
    jwt_secret_key: str = "development-only-replace-me-with-32-random-characters"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 45
    openai_api_key: str | None = None
    gemini_api_key: str | None = None
    llm_provider: str = "simulation"
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    simulation_mode: bool = True
    allowed_origins: str = "http://localhost:5173,http://localhost"

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]


settings = Settings()
