from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://iacs:iacs@localhost:5432/iacs"
    flowable_url: str = "http://localhost:8090/flowable-rest/service"
    flowable_user: str = "rest-admin"
    flowable_password: str = "test"
    keycloak_url: str = "http://localhost:8080"
    keycloak_realm: str = "iacs"
    keycloak_client_id: str = "iacs-backend"
    keycloak_admin_user: str = "admin"
    keycloak_admin_password: str = "admin"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_from: str = "noreply@iacs.local"
    dev_mode: bool = True


settings = Settings()
