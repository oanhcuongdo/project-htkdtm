"""Cau hinh ket noi CSDL PostgreSQL, duong dan kho du lieu tich hop va thiet lap Backend API."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
SRC_DIR = BACKEND_DIR.parent
PROJECT_ROOT = SRC_DIR.parent

INTEGRATED_DATA_DIR = PROJECT_ROOT / "data" / "integrated"
DATABASE_SQL_DIR = SRC_DIR / "database"
AI_NLP_OUTPUTS_DIR = SRC_DIR / "ai_nlp" / "outputs"
AI_NLP_MODELS_DIR = SRC_DIR / "ai_nlp" / "models"
BACKEND_STATE_DIR = PROJECT_ROOT / "data" / "backend_state"


def _load_dotenv_files() -> None:
    """Nap bien moi truong tu file .env trong src/backend, src/ai_nlp hoac thu muc goc nhom."""
    candidate_paths = (
        BACKEND_DIR / ".env",
        SRC_DIR / "ai_nlp" / ".env",
        PROJECT_ROOT / ".env",
    )
    for env_path in candidate_paths:
        if not env_path.exists():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


@dataclass(frozen=True)
class BackendConfig:
    """Thong so cau hinh ket noi PostgreSQL ceramic_bi_db va FastAPI server."""

    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str
    db_schema: str = "public"
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    superset_url: str = "http://localhost:8088"
    superset_username: str = "admin"
    superset_password: str = "admin"
    cors_origins: tuple[str, ...] = (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "http://localhost:3000",
    )

    @classmethod
    def from_env(cls) -> "BackendConfig":
        _load_dotenv_files()
        raw_origins = os.getenv("CORS_ORIGINS", "")
        if raw_origins.strip():
            origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
        else:
            origins = (
                "http://localhost:5173",
                "http://127.0.0.1:5173",
                "http://localhost:4173",
                "http://127.0.0.1:4173",
                "http://localhost:3000",
            )
        return cls(
            db_host=os.getenv("DB_HOST", "localhost"),
            db_port=int(os.getenv("DB_PORT", "5432")),
            db_name=os.getenv("DB_NAME", "ceramic_bi_db"),
            db_user=os.getenv("DB_USER", "postgres"),
            db_password=os.getenv("DB_PASSWORD", "20032005"),
            db_schema=os.getenv("DB_SCHEMA", "public"),
            api_host=os.getenv("API_HOST", "0.0.0.0"),
            api_port=int(os.getenv("API_PORT", "8000")),
            superset_url=os.getenv("SUPERSET_URL", "http://localhost:8088"),
            superset_username=os.getenv("SUPERSET_USERNAME", "admin"),
            superset_password=os.getenv("SUPERSET_PASSWORD", "admin"),
            cors_origins=origins,
        )
