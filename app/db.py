from __future__ import annotations

from copy import deepcopy
import random
import time

import pymysql
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from electricity_cost_audit_v1.app.config import settings


def _ensure_database_exists() -> None:
    connection = pymysql.connect(
        host=settings.mysql_host,
        port=settings.mysql_port,
        user=settings.mysql_user,
        password=settings.mysql_password,
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{settings.mysql_database}` "
                "DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci"
            )
    finally:
        connection.close()


_ensure_database_exists()

engine = create_engine(
    settings.database_url,
    echo=settings.mysql_echo,
    future=True,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


RETRYABLE_MYSQL_ERROR_CODES: dict[int, str] = {
    1205: "lock_wait_timeout",
    1213: "deadlock",
}
DEFAULT_DB_COMMIT_MAX_ATTEMPTS = 3
DEFAULT_DB_RETRY_BASE_DELAY_SECONDS = 0.15
DEFAULT_DB_RETRY_MAX_DELAY_SECONDS = 1.0


RUNTIME_SCHEMA_COLUMNS: dict[str, dict[str, str]] = {
    "parser_jobs": {
        "confidence_score": "FLOAT NULL",
        "requires_review": "TINYINT(1) NOT NULL DEFAULT 0",
        "review_reason": "TEXT NULL",
        "missing_fields_json": "JSON NULL",
        "parse_issue_count": "INT NOT NULL DEFAULT 0",
        "parse_issue_level": "VARCHAR(16) NOT NULL DEFAULT 'low'",
        "error_code": "VARCHAR(64) NULL",
        "error_message": "TEXT NULL",
    },
    "audit_runs": {
        "execution_status": "VARCHAR(32) NOT NULL DEFAULT 'created'",
        "outcome_status": "VARCHAR(32) NULL",
        "review_status": "VARCHAR(32) NOT NULL DEFAULT 'not_required'",
        "current_step_name": "VARCHAR(128) NULL",
        "latest_error_step_seq": "INT NULL",
        "source_quality_status": "VARCHAR(32) NOT NULL DEFAULT 'trusted'",
        "parser_confidence_score": "FLOAT NULL",
        "retry_count": "INT NOT NULL DEFAULT 0",
        "is_retriable": "TINYINT(1) NOT NULL DEFAULT 0",
        "error_category": "VARCHAR(64) NULL",
        "error_source": "VARCHAR(64) NULL",
    },
    "audit_run_steps": {
        "step_type": "VARCHAR(32) NOT NULL DEFAULT 'system'",
        "input_summary_json": "JSON NULL",
        "output_summary_json": "JSON NULL",
        "decision_json": "JSON NULL",
        "error_category": "VARCHAR(64) NULL",
        "error_code": "VARCHAR(64) NULL",
        "error_message": "TEXT NULL",
        "exception_class": "VARCHAR(128) NULL",
        "is_retriable": "TINYINT(1) NOT NULL DEFAULT 0",
        "attempt_no": "INT NOT NULL DEFAULT 1",
        "duration_ms": "INT NULL",
        "started_at": "DATETIME NULL",
        "finished_at": "DATETIME NULL",
    },
}


def ensure_runtime_schema() -> None:
    with engine.begin() as connection:
        inspector = inspect(connection)
        for table_name, column_specs in RUNTIME_SCHEMA_COLUMNS.items():
            if not inspector.has_table(table_name):
                continue
            existing_columns = {item["name"] for item in inspector.get_columns(table_name)}
            for column_name, ddl in column_specs.items():
                if column_name in existing_columns:
                    continue
                connection.execute(text(f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {ddl}"))


def capture_model_state(instance, fields: tuple[str, ...]) -> dict[str, object]:
    return {field: deepcopy(getattr(instance, field)) for field in fields}


def restore_model_state(instance, state: dict[str, object]) -> None:
    for field, value in state.items():
        setattr(instance, field, deepcopy(value))


def extract_mysql_error_code(exc: BaseException) -> int | None:
    original = getattr(exc, "orig", None)
    args = getattr(original, "args", ())
    if args and isinstance(args[0], int):
        return int(args[0])
    return None


def classify_retryable_transaction_error(exc: BaseException) -> str | None:
    if not isinstance(exc, OperationalError):
        return None
    error_code = extract_mysql_error_code(exc)
    if error_code is None:
        return None
    return RETRYABLE_MYSQL_ERROR_CODES.get(error_code)


def _compute_retry_delay_seconds(attempt_no: int) -> float:
    base_delay = min(
        DEFAULT_DB_RETRY_BASE_DELAY_SECONDS * (2 ** max(0, attempt_no - 1)),
        DEFAULT_DB_RETRY_MAX_DELAY_SECONDS,
    )
    jitter = random.uniform(0.0, min(0.05, base_delay / 2))
    return round(base_delay + jitter, 4)


def commit_with_retry(
    db: Session,
    *,
    max_attempts: int = DEFAULT_DB_COMMIT_MAX_ATTEMPTS,
    prepare_next_attempt=None,
) -> int:
    retries_used = 0
    for attempt_no in range(1, max_attempts + 1):
        try:
            db.commit()
            return retries_used
        except OperationalError as exc:
            retry_reason = classify_retryable_transaction_error(exc)
            db.rollback()
            if retry_reason is None or attempt_no >= max_attempts:
                raise
            retries_used = attempt_no
            if prepare_next_attempt is not None:
                prepare_next_attempt(retries_used, retry_reason)
            time.sleep(_compute_retry_delay_seconds(attempt_no))
    return retries_used


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
