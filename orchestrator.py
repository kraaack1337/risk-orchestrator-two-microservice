"""
orchestrator.py — Мозг системы (Шаги [1]–[12] BPMN-схемы).
Читается сверху вниз как обычный сценарий:
  [1-2] Выдать сквозной process_id и защититься от двойного запуска (опыт risk-orchestrator)
  [3-4] Проверить наличие файлов и алиасов (dq.check_files)
  [5-6] Проверить качество данных до расчётов (dq.check_quality)
  [7]   Параллельно запустить 2 микросервиса в потоках (ThreadPoolExecutor)
  [8-9] Дождаться обоих и проверить, не упал ли кто-то
  [10-12] Подсчитать итоги и сохранить финальный статус
"""

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import db
import dq
import services

# Простая защита ресурсов из опыта risk-orchestrator:
# пока идёт расчёт, мы знаем какие ресурсы заняты (SHARED чтение общих позиций / EXCLUSIVE запись витрин)
# и не даём второму случайному клику перетереть таблицы в тот же момент.
_RUN_GUARD = threading.Lock()
_ACTIVE_LOCKS: dict[str, str] = {}


def get_active_locks() -> dict[str, str]:
    """Возвращает текущие занятые ресурсы (для отображения на дашборде)."""
    return dict(_ACTIVE_LOCKS)


def _run_without_orchestrator(process_id: str, target_services: str, scenario: str, t_start: float) -> dict:
    """Режим БЕЗ оркестратора (AS-IS): микросервисы запускаются напрямую без алиасов, заглушек и DQ."""
    db.create_process(process_id, target_services, f"AS-IS:{scenario}")
    db.log_step(
        process_id,
        "ORCHESTRATOR",
        "AS_IS_BYPASS",
        "[AS-IS] Оркестратор выключен: алиасы, заглушки и DQ не работают",
        "WARNING",
        1.0,
        0,
        1,
    )

    if target_services in ("BOTH", "LIMITS"):
        raw_cmdty = db.RAW_DIR / "calypso_marketdataexportreport_vtb_cmdtycurvesund.csv"
        err = (
            f"FileNotFoundError: не найден '{raw_cmdty.name}'. "
            "Без оркестратора шлюз критичности не сработал и заглушка не подключена!"
        )
        db.log_dq(process_id, "LIMITS", "calypso_marketdataexportreport_vtb_cmdtycurvesund", "FILE_MISSING", "CRITICAL", err, raw_cmdty.name)
        db.log_step(process_id, "LIMITS", "L1_LOAD", "[L1] Прямая загрузка файлов (без оркестратора)", "FAILED", 2.0, 0, 0, err)

    if target_services in ("BOTH", "MARKET_RISK_PP"):
        raw_mort = db.RAW_DIR / "prod_repl_clps.pao_mortgage_amortization.csv"
        err = (
            f"FileNotFoundError: не найден '{raw_mort.name}'. "
            "В папке файл с опечаткой 'mortage' и префиксом 'calypso_' — без алиасов оркестратора сервис падает!"
        )
        db.log_dq(process_id, "MARKET_RISK_PP", "prod_repl_clps.pao_mortgage_amortization", "FILE_MISSING", "CRITICAL", err, raw_mort.name)
        db.log_step(process_id, "MARKET_RISK_PP", "R1_LOAD", "[R1] Прямая загрузка файлов (без оркестратора)", "FAILED", 2.0, 0, 0, err)

    if scenario == "BAD_DATA":
        err = "Без проверки DQ битые строки в 'current_notional' попали напрямую в расчёт (ValueError)."
        db.log_dq(process_id, "LIMITS", "calypso_vtb_securities_positions", "DATA_TYPE", "CRITICAL", err, column="current_notional", failed_rows=14)

    db.finish_process(process_id, "FAILED", (time.perf_counter() - t_start) * 1000, summary={"mode": "AS-IS"})
    return db.get_process_details(process_id)


def run_process(
    target_services: str = "BOTH",
    scenario: str = "STANDARD",
    retry_of: str | None = None,
    use_orchestrator: bool = True,
) -> dict:
    """Главный конвейер Оркестратора (или прямой запуск AS-IS при use_orchestrator=False)."""
    db.init_db()

    # Дедупликация двойного клика (как в risk-orchestrator)
    if not _RUN_GUARD.acquire(blocking=False):
        raise RuntimeError("Расчёт уже выполняется! Дождитесь завершения текущего запуска.")

    t_start = time.perf_counter()
    process_id = str(uuid.uuid4())

    try:
        if not use_orchestrator:
            return _run_without_orchestrator(process_id, target_services, scenario, t_start)

        # [1-2] Старт и генерация сквозного process_id
        db.create_process(process_id, target_services, scenario, retry_of=retry_of)
        init_label = (
            f"[1-2] Повторный запуск (Retry для {retry_of[:8]}...)"
            if retry_of
            else "[1-2] Старт и генерация сквозного process_id"
        )
        db.log_step(process_id, "ORCHESTRATOR", "STEP_1_2_INIT", init_label, "SUCCESS", 1.0, 1)

        # Резервируем ресурсы (общая таблица позиций в режиме SHARED, витрины — EXCLUSIVE)
        _ACTIVE_LOCKS["SHARED:calypso_vtb_securities_positions"] = process_id[:8]
        if target_services in ("BOTH", "LIMITS"):
            _ACTIVE_LOCKS["EXCLUSIVE:stg_calypso_trade & mart_limit_breaches"] = process_id[:8]
        if target_services in ("BOTH", "MARKET_RISK_PP"):
            _ACTIVE_LOCKS["EXCLUSIVE:mart_v_0409634_v1"] = process_id[:8]

        # [3-4] Входной контроль файлов и алиасов
        files_ok, files = dq.check_files(process_id, target_services, scenario)
        if not files_ok:
            db.finish_process(process_id, "FAILED", (time.perf_counter() - t_start) * 1000)
            return db.get_process_details(process_id)

        # [5-6] Проверка качества данных (DQ)
        dq_ok = dq.check_quality(process_id, files, target_services, scenario)
        if not dq_ok:
            db.finish_process(process_id, "FAILED", (time.perf_counter() - t_start) * 1000)
            return db.get_process_details(process_id)

        # [7] Параллельный запуск микросервисов
        svc_count = 2 if target_services == "BOTH" else 1
        db.log_step(process_id, "ORCHESTRATOR", "STEP_7_LAUNCH", "[7] Параллельный запуск микросервисов", "SUCCESS", 0.5, svc_count)

        results = {}
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = {}
            if target_services in ("BOTH", "LIMITS"):
                futures["LIMITS"] = pool.submit(services.run_limits, process_id, files, scenario)
            if target_services in ("BOTH", "MARKET_RISK_PP"):
                futures["MARKET_RISK_PP"] = pool.submit(services.run_market_risk, process_id, files, scenario)

            for name, fut in futures.items():
                results[name] = fut.result()

        # [8-9] Синхронизация и проверка ответов микросервисов
        failed = [r for r in results.values() if r.get("status") == "FAILED"]
        if failed:
            err_msg = failed[0].get("error", "Ошибка расчёта в микросервисе")
            db.log_step(process_id, "ORCHESTRATOR", "STEP_8_9_SYNC", "[8-9] Синхронизация ответов сервисов", "FAILED", 0.5, len(results), 0, err_msg)
            db.finish_process(process_id, "FAILED", (time.perf_counter() - t_start) * 1000, summary=results)
            return db.get_process_details(process_id)

        db.log_step(process_id, "ORCHESTRATOR", "STEP_8_9_SYNC", "[8-9] Синхронизация ответов сервисов", "SUCCESS", 0.5, len(results))

        # [10-12] Финализация процесса
        total_ms = (time.perf_counter() - t_start) * 1000
        db.log_step(process_id, "ORCHESTRATOR", "STEP_10_12_FINAL", "[10-12] Финализация и публикация витрин", "SUCCESS", 0.5, len(results))
        db.finish_process(process_id, "SUCCESS", total_ms, summary=results)
        return db.get_process_details(process_id)

    finally:
        _ACTIVE_LOCKS.clear()
        _RUN_GUARD.release()
