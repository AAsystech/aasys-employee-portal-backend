from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str
    frontend_origin: str = "http://localhost:5173"
    allowed_email_domain: str = "mycompany.com"
    admin_email: str
    neon_auth_url: str
    neon_auth_issuer: str | None = None
    neon_auth_audience: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
