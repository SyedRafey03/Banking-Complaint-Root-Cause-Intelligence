"""Application configuration and runtime settings."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass
class Settings:
    db_engine: str = field(default_factory=lambda: os.getenv("DB_ENGINE", "mysql").strip().lower())
    mysql_host: str = field(default_factory=lambda: os.getenv("MYSQL_HOST", "localhost").strip())
    mysql_port: int = field(default_factory=lambda: int(os.getenv("MYSQL_PORT", "3306")))
    mysql_database: str = field(
        default_factory=lambda: os.getenv("MYSQL_DATABASE", "banking_complaint_intelligence").strip()
    )
    mysql_user: str = field(default_factory=lambda: os.getenv("MYSQL_USER", "bank_app").strip())
    mysql_password: str = field(default_factory=lambda: os.getenv("MYSQL_PASSWORD", "").strip())
    database_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "data" / "banking_complaints.db"))
        )
    )
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    openai_base_url: str = field(
        default_factory=lambda: os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
    )
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip())
    cors_origins: list[str] = field(
        default_factory=lambda: [
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if origin.strip()
        ]
    )

    @property
    def llm_enabled(self) -> bool:
        return bool(self.openai_api_key)


settings = Settings()
