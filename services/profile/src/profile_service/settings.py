from pydantic import Field, SecretStr
from pydantic_settings import SettingsConfigDict
from sqlalchemy.engine import URL, make_url

from common.settings import ServiceSettings


class ProfileSettings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="PROFILE_", populate_by_name=True)
    demo_mode: bool = False
    database_url: SecretStr | None = None
    redis_url: SecretStr | None = None
    cache_ttl_s: int = Field(default=604800, gt=0, le=604800)
    postgres_host: str | None = Field(None, validation_alias="POSTGRES_HOST")
    postgres_port: int = Field(5432, validation_alias="POSTGRES_PORT")
    postgres_user: str = Field("ideaval", validation_alias="POSTGRES_USER")
    postgres_password: SecretStr | None = Field(None, validation_alias="POSTGRES_PASSWORD")
    app_db: str = Field("app", validation_alias="APP_DB")
    redis_host: str | None = Field(None, validation_alias="REDIS_HOST")
    redis_port: int = Field(6379, validation_alias="REDIS_PORT")
    redis_password: SecretStr | None = Field(None, validation_alias="REDIS_PASSWORD")

    def database(self) -> URL | None:
        if self.database_url:
            return make_url(self.database_url.get_secret_value()).set(
                drivername="postgresql+psycopg"
            )
        if self.postgres_host:
            return URL.create(
                "postgresql+psycopg",
                username=self.postgres_user,
                host=self.postgres_host,
                password=self.postgres_password.get_secret_value()
                if self.postgres_password
                else None,
                port=self.postgres_port,
                database=self.app_db,
            )
        return None
