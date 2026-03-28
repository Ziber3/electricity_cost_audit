from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
PACKAGE_ROOT = BASE_DIR.parent
PROJECT_ROOT = PACKAGE_ROOT.parent

load_dotenv(PROJECT_ROOT / ".env")


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    app_name = "electricity_cost_audit_v1"
    app_version = "0.1.0"
    debug = _as_bool(os.getenv("DEBUG"), default=False)

    mysql_host = os.getenv("MYSQL_HOST", "127.0.0.1")
    mysql_port = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user = os.getenv("MYSQL_USER", "root")
    mysql_password = os.getenv("MYSQL_PASSWORD", "123456")
    mysql_database = os.getenv("ELECTRICITY_AUDIT_MYSQL_DATABASE", "electricity_cost_audit_v1")
    mysql_echo = _as_bool(os.getenv("MYSQL_ECHO"), default=False)
    upload_dir = os.getenv(
        "ELECTRICITY_AUDIT_UPLOAD_DIR",
        str(PACKAGE_ROOT / "uploads"),
    )
    ocr_provider = os.getenv("ELECTRICITY_AUDIT_OCR_PROVIDER", "").strip()
    ocr_endpoint = os.getenv("ELECTRICITY_AUDIT_OCR_ENDPOINT", "").strip()
    ocr_api_key = os.getenv("ELECTRICITY_AUDIT_OCR_API_KEY", "").strip()

    database_url = os.getenv(
        "ELECTRICITY_AUDIT_DATABASE_URL",
        (
            f"mysql+pymysql://{mysql_user}:{mysql_password}"
            f"@{mysql_host}:{mysql_port}/{mysql_database}"
            "?charset=utf8mb4"
        ),
    )


settings = Settings()
