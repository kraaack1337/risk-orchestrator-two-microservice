"""
db.py — Максимально простой модуль работы с базой данных SQLite (в режиме WAL).
Здесь лежат пути к папкам и простые функции записи логов, ошибок DQ и витрин.
"""

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

# Все пути проекта в одном месте
BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
REF_DIR = BASE_DIR / "data" / "reference"
DB_PATH = BASE_DIR / "db" / "orchestrator.db"
SCHEMA_PATH = BASE_DIR / "db" / "schema.sql"
REGISTRY_PATH = REF_DIR / "table_registry.json"
LIMITS_PATH = REF_DIR / "book_limits.json"

# Единая блокировка записи (опыт из risk-orchestrator: WAL + Lock = 0 ошибок "database is locked")
_DB_LOCK = threading.Lock()


def now_str() -> str:
    """Текущее локальное время в читаемом формате с миллисекундами."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def get_conn() -> sqlite3.Connection:
    """Открывает соединение с SQLite в быстром режиме WAL и включает внешние ключи."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """Создаёт все таблицы по файлу db/schema.sql, если их ещё нет."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with _DB_LOCK, get_conn() as conn:
        conn.executescript(sql)


def create_process(process_id: str, services: str, scenario: str, retry_of: str | None = None) -> None:
    """Шаг [1-2] BPMN: регистрирует новый запуск со сквозным process_id."""
    with _DB_LOCK, get_conn() as conn:
        conn.execute(
            """
            INSERT INTO processes (process_id, started_at, status, target_services, scenario, retry_of_process_id)
            VALUES (?, ?, 'RUNNING', ?, ?, ?)
            """,
            (process_id, now_str(), services, scenario, retry_of),
        )


def log_step(
    process_id: str,
    service: str,
    step_code: str,
    step_name: str,
    status: str,
    duration_ms: float,
    rows: int = 0,
    warnings: int = 0,
    error: str | None = None,
) -> None:
    """Записывает один выполненный шаг (оркестратора или микросервиса) в step_logs."""
    ts = now_str()
    with _DB_LOCK, get_conn() as conn:
        conn.execute(
            """
            INSERT INTO step_logs (
                process_id, service_name, step_code, step_name, status,
                started_at, finished_at, duration_ms, rows_processed, warning_count, error_message
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (process_id, service, step_code, step_name, status, ts, ts, round(duration_ms, 2), rows, warnings, error),
        )


def log_dq(
    process_id: str,
    service: str,
    table: str,
    rule: str,
    severity: str,
    description: str,
    file_name: str | None = None,
    column: str | None = None,
    failed_rows: int = 0,
) -> None:
    """Записывает сообщение о качестве данных (INFO / WARNING / CRITICAL) в dq_errors."""
    with _DB_LOCK, get_conn() as conn:
        conn.execute(
            """
            INSERT INTO dq_errors (
                process_id, service_name, table_name, file_name, column_name,
                rule_type, severity, failed_rows_count, description, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (process_id, service, table, file_name, column, rule, severity, failed_rows, description, now_str()),
        )


def save_rows(sql: str, rows: list[tuple]) -> None:
    """Пакетная вставка строк в staging-таблицы или выходные витрины."""
    if not rows:
        return
    with _DB_LOCK, get_conn() as conn:
        conn.executemany(sql, rows)


def finish_process(process_id: str, status: str, duration_ms: float, summary: dict | None = None) -> None:
    """Шаг [10] BPMN: закрывает процесс и автоматически считает итоги по process_id."""
    summary_text = json.dumps(summary, ensure_ascii=False) if summary else None
    with _DB_LOCK, get_conn() as conn:
        conn.execute(
            """
            UPDATE processes
            SET status = ?,
                finished_at = ?,
                duration_ms = ?,
                total_warnings = (SELECT COUNT(*) FROM dq_errors WHERE process_id = ? AND severity = 'WARNING'),
                total_errors   = (SELECT COUNT(*) FROM dq_errors WHERE process_id = ? AND severity = 'CRITICAL'),
                limit_breaches_count = (
                    SELECT COUNT(*) FROM mart_limit_breaches WHERE process_id = ? AND status = 'LIMIT_BREACH'
                ),
                summary_json = ?
            WHERE process_id = ?
            """,
            (status, now_str(), round(duration_ms, 2), process_id, process_id, process_id, summary_text, process_id),
        )


def list_processes(limit: int = 30) -> list[dict]:
    """Возвращает последние запуски для таблицы истории на дашборде."""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM processes ORDER BY rowid DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_process_details(process_id: str) -> dict | None:
    """Собирает ВСЮ информацию по одному сквозному process_id (шаги, DQ и обе витрины)."""
    with get_conn() as conn:
        proc = conn.execute("SELECT * FROM processes WHERE process_id = ?", (process_id,)).fetchone()
        if not proc:
            return None
        steps = conn.execute("SELECT * FROM step_logs WHERE process_id = ? ORDER BY id", (process_id,)).fetchall()
        dq = conn.execute("SELECT * FROM dq_errors WHERE process_id = ? ORDER BY id", (process_id,)).fetchall()
        limits = conn.execute(
            "SELECT * FROM mart_limit_breaches WHERE process_id = ? ORDER BY utilization_prc DESC", (process_id,)
        ).fetchall()
        pp_mart = conn.execute(
            "SELECT * FROM mart_v_0409634_v1 WHERE process_id = ? ORDER BY id", (process_id,)
        ).fetchall()
        return {
            "process": dict(proc),
            "steps": [dict(r) for r in steps],
            "dq_errors": [dict(r) for r in dq],
            "limits_mart": [dict(r) for r in limits],
            "pp_mart": [dict(r) for r in pp_mart],
        }


def reset_db() -> None:
    """Полностью очищает историю запусков и витрины (кнопка «Сбросить стенд»)."""
    tables = [
        "mart_v_0409634_v1",
        "mart_limit_breaches",
        "stg_calypso_riskmeasure_rmunderlying",
        "stg_calypso_riskmeasure_productcurrency",
        "stg_calypso_riskmeasure_rmmktdata",
        "stg_calypso_trade",
        "dq_errors",
        "step_logs",
        "processes",
    ]
    with _DB_LOCK, get_conn() as conn:
        conn.execute("PRAGMA foreign_keys = OFF;")
        for t in tables:
            conn.execute(f"DELETE FROM {t};")
        conn.execute("DELETE FROM sqlite_sequence;")
        conn.execute("PRAGMA foreign_keys = ON;")
