from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "MediMatch"
    app_env: str = "development"
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "medimatch"

    elasticsearch_url: str = "http://localhost:9200"
    elasticsearch_drug_index: str = "medimatch-drugs"
    elasticsearch_interaction_index: str = "medimatch-interactions"
    elasticsearch_verify_certs: bool = False

    cors_origins: str = "*"
    search_max_page_size: int = 100

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
