from pathlib import Path
from urllib.parse import quote_plus

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = PROJECT_ROOT / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development")
    app_host: str = Field(default="127.0.0.1")
    app_port: int = Field(default=8000)
    frontend_origin: str = Field(default="http://localhost:5173")

    cookie_secure: bool = Field(default=False)
    cookie_samesite: str = Field(default="lax")
    session_cookie_name: str = Field(default="vpms_session")
    session_idle_timeout_minutes: int = Field(default=30)
    session_absolute_hours: int = Field(default=12)
    default_hold_minutes: int = Field(default=15)
    display_timezone: str = Field(default="Asia/Karachi")

    db_host: str = Field(default="127.0.0.1")
    db_port: int = Field(default=3306)
    db_user: str = Field(default="vpms_app")
    db_password: str = Field(default="")
    db_name: str = Field(default="vpms_db")

    test_db_host: str = Field(default="127.0.0.1")
    test_db_port: int = Field(default=3306)
    test_db_user: str = Field(default="vpms_app")
    test_db_password: str = Field(default="")
    test_db_name: str = Field(default="vpms_test_db")

    admin_seed_name: str = Field(default="System Administrator")
    admin_seed_email: str = Field(default="admin@vpms.local")
    admin_seed_password: str = Field(default="")
    demo_seed_password: str = Field(default="")

    def _build_mysql_url(self, user: str, password: str, host: str, port: int, name: str) -> str:
        u = quote_plus(user)
        p = quote_plus(password)
        return f"mysql+pymysql://{u}:{p}@{host}:{port}/{name}?charset=utf8mb4"

    @property
    def database_url(self) -> str:
        return self._build_mysql_url(
            self.db_user, self.db_password, self.db_host, self.db_port, self.db_name
        )

    @property
    def test_database_url(self) -> str:
        return self._build_mysql_url(
            self.test_db_user,
            self.test_db_password,
            self.test_db_host,
            self.test_db_port,
            self.test_db_name,
        )


settings = Settings()
