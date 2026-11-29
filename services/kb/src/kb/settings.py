from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy.engine import URL, make_url

from common.settings import ServiceSettings


class Settings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="KB_", populate_by_name=True, extra="ignore")

    database_url: SecretStr | None = None
    postgres_host: str | None = Field(default=None, validation_alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, validation_alias="POSTGRES_PORT")
    postgres_user: str = Field(default="ideaval", validation_alias="POSTGRES_USER")
    postgres_password: SecretStr | None = Field(default=None, validation_alias="POSTGRES_PASSWORD")
    database: str = "kb"
    fixture: bool = False
    model_dir: Path = Path("/opt/kb-models")
    offline_models: bool = True

    def db_url(self) -> URL | None:
        if self.database_url:
            return make_url(self.database_url.get_secret_value()).set(
                drivername="postgresql+psycopg"
            )
        if not self.postgres_host:
            return None
        password = self.postgres_password
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=password.get_secret_value() if password else None,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.database,
        )
