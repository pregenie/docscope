"""API configuration"""


from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from ..runtime.paths import profile_path


class APIConfig(BaseSettings):
    """API configuration settings"""

    model_config = SettingsConfigDict(env_prefix="DOCSCOPE_", extra="ignore")

    # Application settings
    app_name: str = "DocScope API"
    app_version: str = "1.0.0"
    version: str = "1.0.0"  # API version
    debug: bool = False
    production: bool = False

    # Server settings
    host: str = "127.0.0.1"
    port: int = Field(default=8080)
    workers: int = 1
    allowed_hosts: list[str] = ["127.0.0.1", "localhost", "[::1]"]
    reload: bool = Field(default=False)

    # CORS settings
    cors_enabled: bool = False
    cors_origins: list[str] = []
    cors_credentials: bool = True
    cors_methods: list[str] = ["*"]
    cors_headers: list[str] = ["*"]

    # API settings
    api_prefix: str = "/api/v1"
    docs_url: str = "/docs"
    redoc_url: str = "/redoc"
    openapi_url: str = "/openapi.json"

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 100
    rate_limit_period: int = 60  # seconds

    # Authentication
    auth_enabled: bool = True
    secret_key: str = Field(default_factory=lambda: __import__("secrets").token_urlsafe(32))
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    # Database
    database_url: str | None = Field(default=None)

    # Search index
    search_index_dir: str = Field(
        default_factory=lambda: str(profile_path() / "search_index"),
        validation_alias="DOCSCOPE_INDEX_DIR",
    )

    # WebSocket settings
    ws_enabled: bool = True
    ws_ping_interval: int = 30
    ws_ping_timeout: int = 10

    # File upload settings
    max_upload_size: int = 100 * 1024 * 1024  # 100MB
    allowed_upload_extensions: list[str] = [
        ".md",
        ".txt",
        ".pdf",
        ".json",
        ".yaml",
        ".yml",
        ".py",
        ".js",
        ".go",
        ".rs",
        ".java",
        ".cpp",
        ".c",
        ".html",
        ".htm",
        ".xml",
        ".csv",
        ".tsv",
    ]

    # Pagination defaults
    default_page_size: int = 20
    max_page_size: int = 100

    # Cache settings
    cache_enabled: bool = True
    cache_ttl: int = 300  # seconds

    # Monitoring
    metrics_enabled: bool = True
    health_check_enabled: bool = True


# Global config instance
api_config = APIConfig()


def get_settings() -> APIConfig:
    """Get API configuration settings"""
    return api_config
