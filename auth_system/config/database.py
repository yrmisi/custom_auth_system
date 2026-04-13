from typing import Annotated

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from .paths import ENVS_DIR


class DatabaseConfig(BaseSettings):
    """
    Configuration for the database.
    """

    user: Annotated[str, Field(alias="POSTGRES_USER")] = "user"
    password: Annotated[SecretStr, Field(alias="POSTGRES_PASSWORD")] = SecretStr("")
    host: Annotated[str, Field(alias="POSTGRES_HOST")] = "localhost"
    port: int = 5432
    name: Annotated[str, Field(alias="POSTGRES_DB")] = "auth_system"
    pool: bool = True

    model_config = SettingsConfigDict(
        env_file=ENVS_DIR / ".env.postgres-prod",
        env_file_encoding="utf-8",
        extra="ignore",
    )
