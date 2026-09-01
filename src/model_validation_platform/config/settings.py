from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    fred_api_key: str | None = None

    database_url: str = (
        "sqlite:///./data/model_validation.db"
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()