from pydantic import BaseModel

from .database import DatabaseConfig


class Settings(BaseModel):
    """
    Configuration for the application.
    """

    db: DatabaseConfig = DatabaseConfig()


settings = Settings()
