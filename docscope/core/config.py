"""Configuration management for DocScope"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ..runtime.paths import prepare_profile, profile_path


@dataclass
class ScannerConfig:
    """Scanner configuration"""

    paths: list[dict[str, Any]] = field(default_factory=list)
    ignore: list[str] = field(default_factory=list)
    formats: dict[str, dict[str, Any]] = field(default_factory=dict)
    workers: int = 4


@dataclass
class SearchConfig:
    """Search engine configuration"""

    engine: str = "whoosh"
    settings: dict[str, Any] = field(default_factory=dict)
    scoring: dict[str, Any] = field(default_factory=dict)


@dataclass
class StorageConfig:
    """Storage configuration"""

    backend: str = "sqlite"
    sqlite: dict[str, Any] = field(default_factory=dict)
    cache: dict[str, Any] = field(default_factory=dict)


@dataclass
class ServerConfig:
    """Server configuration"""

    host: str = "127.0.0.1"
    port: int = 8080
    workers: int = 1
    reload: bool = False
    cors: dict[str, Any] = field(default_factory=dict)
    auth: dict[str, Any] = field(default_factory=dict)
    rate_limit: dict[str, Any] = field(default_factory=dict)


@dataclass
class LoggingConfig:
    """Logging configuration"""

    level: str = "INFO"
    format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    file: str | None = None
    console: bool = True


class Config:
    """Main configuration class for DocScope"""

    def __init__(self, config_file: str | None = None, profile=None):
        """Initialize configuration from file or defaults"""
        self.profile = profile_path(profile)
        self.config_file = str(
            config_file or os.environ.get("DOCSCOPE_CONFIG") or self._find_config_file()
        )
        self.data = self._load_config()

        # Parse configuration sections
        self.scanner = self._parse_scanner_config()
        self.search = self._parse_search_config()
        self.storage = self._parse_storage_config()
        self.server = self._parse_server_config()
        self.logging = self._parse_logging_config()

        # Additional settings
        self.version = self.data.get("version", "1.0")
        self.project = self.data.get("project", "DocScope")
        self.plugins = self.data.get("plugins", {})
        self.monitoring = self.data.get("monitoring", {})

        # Ensure directories exist
        self._ensure_directories()

    def _find_config_file(self) -> str:
        """Find configuration file in common locations"""
        return str(self.profile / "config.yaml")

    def _load_config(self) -> dict[str, Any]:
        """Load configuration from YAML file"""
        if not self.config_file or not Path(self.config_file).exists():
            return self._get_defaults()

        try:
            with open(self.config_file) as f:
                data = yaml.safe_load(f) or {}
                if not isinstance(data, dict):
                    raise ValueError("Configuration must be a YAML mapping")
                return data
        except Exception as e:
            raise ValueError(f"Cannot load configuration {self.config_file}: {e}") from e

    def _get_defaults(self) -> dict[str, Any]:
        """Get default configuration"""
        return {
            "version": "1.0",
            "scanner": {
                "paths": [],
                "ignore": ["**/__pycache__", "**/.git", "**/node_modules"],
                "formats": {
                    "markdown": {"enabled": True, "extensions": [".md"]},
                    "text": {"enabled": True, "extensions": [".txt"]},
                },
            },
            "search": {
                "engine": "whoosh",
                "settings": {
                    "fuzzy": True,
                    "max_results": 100,
                    "highlight": True,
                },
            },
            "storage": {"backend": "sqlite", "sqlite": {"path": str(self.profile / "docscope.db")}},
            "server": {
                "host": "127.0.0.1",
                "port": 8080,
                "workers": 1,
            },
            "logging": {
                "level": "INFO",
                "console": True,
            },
        }

    def _parse_scanner_config(self) -> ScannerConfig:
        """Parse scanner configuration"""
        scanner_data = self.data.get("scanner", {})
        return ScannerConfig(
            paths=scanner_data.get("paths", []),
            ignore=scanner_data.get("ignore", []),
            formats=scanner_data.get("formats", {}),
            workers=scanner_data.get("workers", 4),
        )

    def _parse_search_config(self) -> SearchConfig:
        """Parse search configuration"""
        search_data = self.data.get("search", {})
        return SearchConfig(
            engine=search_data.get("engine", "whoosh"),
            settings=search_data.get("settings", {}),
            scoring=search_data.get("scoring", {}),
        )

    def _parse_storage_config(self) -> StorageConfig:
        """Parse storage configuration"""
        storage_data = self.data.get("storage", {})
        return StorageConfig(
            backend=storage_data.get("backend", "sqlite"),
            sqlite={"path": str(self.profile / "docscope.db"), **storage_data.get("sqlite", {})},
            cache=storage_data.get("cache", {}),
        )

    def _parse_server_config(self) -> ServerConfig:
        """Parse server configuration"""
        server_data = self.data.get("server", {})
        return ServerConfig(
            host=server_data.get("host", "127.0.0.1"),
            port=server_data.get("port", 8080),
            workers=server_data.get("workers", 1),
            reload=server_data.get("reload", False),
            cors=server_data.get("cors", {}),
            auth=server_data.get("auth", {}),
            rate_limit=server_data.get("rate_limit", {}),
        )

    def _parse_logging_config(self) -> LoggingConfig:
        """Parse logging configuration"""
        logging_data = self.data.get("logging", {})
        return LoggingConfig(
            level=logging_data.get("level", "INFO"),
            format=logging_data.get(
                "format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
            ),
            file=logging_data.get("file"),
            console=logging_data.get("console", True),
        )

    def _ensure_directories(self):
        """Ensure required directories exist"""
        # Expand home directory in paths
        if self.storage.sqlite.get("path"):
            db_path = Path(os.path.expanduser(self.storage.sqlite["path"]))
            db_path.parent.mkdir(parents=True, exist_ok=True)

        if self.logging.file:
            log_path = Path(os.path.expanduser(self.logging.file))
            log_path.parent.mkdir(parents=True, exist_ok=True)

        prepare_profile(self.profile)

        # Create plugins directory if enabled
        if self.plugins.get("enabled"):
            plugin_dir = Path(
                os.path.expanduser(self.plugins.get("directory", str(self.profile / "plugins")))
            )
            plugin_dir.mkdir(parents=True, exist_ok=True)

    def save(self, path: str | None = None):
        """Save configuration to file"""
        save_path = path or self.config_file
        with open(save_path, "w") as f:
            yaml.dump(self.data, f, default_flow_style=False, sort_keys=False)

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value by dot-separated key"""
        keys = key.split(".")
        value = self.data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value
