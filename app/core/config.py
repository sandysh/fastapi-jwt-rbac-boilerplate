from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    debug: bool = False

    # JWT / auth
    secret_key: str = "change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Role assigned to users created via public registration.
    default_user_role: str = "user"
    # Users holding this role bypass all permission checks (like a superuser).
    admin_role: str = "admin"


settings = Settings()
