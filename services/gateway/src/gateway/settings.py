from collections.abc import Iterator
from contextlib import contextmanager

import httpx
from pydantic import Field, SecretStr
from pydantic_settings import SettingsConfigDict

from common import context
from common.http import ServiceClient
from common.settings import ServiceSettings


class GatewaySettings(ServiceSettings):
    model_config = SettingsConfigDict(env_prefix="GATEWAY_")
    demo_mode: bool = False
    orchestrator_url: str | None = Field(default=None, validation_alias="ORCHESTRATOR_URL")
    profile_url: str | None = Field(default=None, validation_alias="PROFILE_URL")
    kb_url: str | None = Field(default=None, validation_alias="KB_URL")
    agentops_url: str | None = Field(default=None, validation_alias="AGENTOPS_URL")
    jwt_secret: SecretStr | None = Field(None, validation_alias="JWT_SECRET")
    jwt_expire_minutes: int = Field(60, ge=1, le=60, validation_alias="JWT_EXPIRE_MINUTES")
    redis_host: str | None = Field(None, validation_alias="REDIS_HOST")
    redis_port: int = Field(6379, validation_alias="REDIS_PORT")
    redis_password: SecretStr | None = Field(None, validation_alias="REDIS_PASSWORD")


@contextmanager
def trusted_user(user: str | None) -> Iterator[None]:
    token = context.user_id_var.set(user)
    try:
        yield
    finally:
        context.user_id_var.reset(token)


def client(url: str | None, transport: httpx.AsyncBaseTransport | None) -> ServiceClient | None:
    try:
        parsed = httpx.URL(url or "")
    except httpx.InvalidURL:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.host:
        return None
    return ServiceClient(str(parsed), timeout=httpx.Timeout(5), transport=transport)
