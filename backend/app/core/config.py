from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="MRSUPPORT_", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: str = Field(description="URL SQLAlchemy do PostgreSQL")
    secret_key: str = Field(min_length=32, description="Segredo de assinatura dos JWT")
    token_pepper: str = Field(min_length=32, description="Pepper HMAC para hash de tokens")
    ambiente: str = "producao"
    cookie_secure: bool = False
    log_level: str = "INFO"
    access_token_expire_minutes: int = 480
    max_payload_bytes: int = 2 * 1024 * 1024

    @field_validator("secret_key", "token_pepper")
    @classmethod
    def nao_aceitar_valores_exemplo(cls, valor: str) -> str:
        if "GERAR_COM" in valor or valor.lower() in {"secret", "changeme", "senha"}:
            raise ValueError("Substitua os valores de exemplo por segredos aleatórios reais")
        return valor


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
