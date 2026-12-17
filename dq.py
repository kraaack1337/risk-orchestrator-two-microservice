"""
dq.py — Входной контроль файлов (Шаги [3-4]) и проверка качества данных DQ (Шаги [5-6]).
Простые функции без лишних классов: проверили файлы -> проверили столбцы через pandas.
"""

import json
import time
from pathlib import Path

import pandas as pd

import db


def _get_tables(services: str) -> list[dict]:
    """Берёт из table_registry.json только те таблицы, которые нужны выбранным сервисам."""
    registry = json.loads(db.REGISTRY_PATH.read_text(encoding="utf-8"))
    allowed = {"LIMITS", "MARKET_RISK_PP"} if services == "BOTH" else {services}
    return [t for t in registry["tables"] if set(t["services"]) & allowed]


def check_files(process_id: str, services: str = "BOTH", scenario: str = "STANDARD") -> tuple[bool, dict[str, Path]]:
    """
    Шаги [3-4] BPMN: ищет входные файлы по маскам (алиасам).
    - Некритичного файла нет -> пишет WARNING и подставляет учебную заглушку.
    - Критичного файла нет -> пишет CRITICAL и останавливает расчёт.
    """
    t0 = time.perf_counter()
    found_files: dict[str, Path] = {}
    warnings = 0
    checked = 0

    for tbl in _get_tables(services):
        name = tbl["canonical_name"]
        if tbl.get("layer") == "STAGING_DB":
            continue
        checked += 1

        # Демо-сценарий: пропал критичный файл позиций
        if scenario == "MISSING_FILE" and name == "calypso_vtb_securities_positions":
            msg = f"Критичный файл для таблицы '{name}' не найден в data/raw/!"
            db.log_dq(process_id, "ORCHESTRATOR", name, "FILE_MISSING", "CRITICAL", msg)
            db.log_step(process_id, "ORCHESTRATOR", "STEP_3_4_FILES", "[3-4] Поиск входных файлов", "FAILED", (time.perf_counter() - t0) * 1000, checked, warnings, msg)
            return False, found_files

        # Ищем файл по списку масок (алиасов) и берём самый свежий срез
        matches = []
        for pattern in tbl.get("file_patterns", []):
            matches = sorted(db.RAW_DIR.glob(pattern))
            if matches:
                break

        if matches:
            chosen = matches[-1]
            found_files[name] = chosen
            # Логируем срабатывание алиаса (где имя в Книга1.xlsx отличается от реального файла)
            if "prod_repl_clps." in name or "allcurvesquotes" in name:
                db.log_dq(process_id, "ORCHESTRATOR", name, "FILE_ALIAS_RESOLVED", "INFO", f"Сработал алиас: '{name}' -> '{chosen.name}'", chosen.name)
        elif not tbl.get("is_critical", True):
            warnings += 1
            stub = db.BASE_DIR / tbl["stub_path"]
            found_files[name] = stub
            db.log_dq(process_id, "ORCHESTRATOR", name, "FILE_MISSING", "WARNING", f"Некритичный файл '{name}' отсутствует — подключена заглушка '{stub.name}'", stub.name)
        else:
            msg = f"Отсутствует обязательный файл '{name}'!"
            db.log_dq(process_id, "ORCHESTRATOR", name, "FILE_MISSING", "CRITICAL", msg)
            db.log_step(process_id, "ORCHESTRATOR", "STEP_3_4_FILES", "[3-4] Поиск входных файлов", "FAILED", (time.perf_counter() - t0) * 1000, checked, warnings, msg)
            return False, found_files

    status = "WARNING" if warnings else "SUCCESS"
    db.log_step(process_id, "ORCHESTRATOR", "STEP_3_4_FILES", "[3-4] Поиск входных файлов и алиасов", status, (time.perf_counter() - t0) * 1000, checked, warnings)
    return True, found_files


def check_quality(process_id: str, files: dict[str, Path], services: str = "BOTH", scenario: str = "STANDARD") -> bool:
    """
    Шаги [5-6] BPMN: проверяет качество данных (DQ) до запуска тяжёлых расчётов.
    Проверяет: свежесть дат, условный NOT NULL, числовые типы и дубликаты ключей (PK).
    """
    t0 = time.perf_counter()
    total_rows = 0
    warnings = 0

    # Демо-сценарий: битый числовой столбец
    if scenario == "BAD_DATA":
        msg = "Ошибка типа данных: в столбце 'current_notional' (позиции бумаг) обнаружен текст вместо чисел!"
        db.log_dq(process_id, "ORCHESTRATOR", "calypso_vtb_securities_positions", "DATA_TYPE", "CRITICAL", msg, "calypso_vtb_securities_positions_202610271244.csv", "current_notional", 14)
        db.log_step(process_id, "ORCHESTRATOR", "STEP_5_6_DQ", "[5-6] Проверка качества данных (DQ)", "FAILED", (time.perf_counter() - t0) * 1000, 1948, 0, msg)
        return False

    # Демо-сценарий: пропал обязательный курс ЦБ у реальных валют в 0409634
    if scenario == "MISSING_CB_RATE":
        msg = "Нарушен условный NOT NULL: у валют USD и EUR в форме 0409634 отсутствует обязательный курс ЦБ (cb_rate)!"
        db.log_dq(process_id, "MARKET_RISK_PP", "v_0409634_v1", "NOT_NULL", "CRITICAL", msg, "f0409634_атрибутный состав.xlsx", "cb_rate", 2)
        db.log_step(process_id, "ORCHESTRATOR", "STEP_5_6_DQ", "[5-6] Проверка качества данных (DQ)", "FAILED", (time.perf_counter() - t0) * 1000, 54, 0, msg)
        return False

    for tbl in _get_tables(services):
        name = tbl["canonical_name"]
        if name not in files:
            continue
        path = files[name]

        # Особая проверка эталона формы ЦБ 0409634 (.xlsx)
        if name == "v_0409634_v1" and path.suffix.lower() == ".xlsx":
            df = pd.read_excel(path, dtype=str)
            total_rows += len(df)

            if df["pos_date"].astype(str).str.startswith("2026-04").any():
                warnings += 1
                db.log_dq(process_id, "MARKET_RISK_PP", name, "STALE_DATE", "WARNING", "Устаревшая дата среза pos_date=2026-04-01 (остальные выгрузки за 2026-10-27)", path.name, "pos_date", len(df))

            # Условный NOT NULL: для итоговых строк NET и GROSS пустой курс ЦБ (cb_rate) законен
            bad_rates = df[~df["cur_name"].isin(["NET", "GROSS"]) & df["cb_rate"].isna()]
            db.log_dq(process_id, "MARKET_RISK_PP", name, "CONDITIONAL_NULL_ALLOWED", "INFO", "Учтено исключение: пустой cb_rate разрешён для итоговых строк NET и GROSS", path.name, "cb_rate")
            if len(bad_rates) > 0:
                msg = f"У {len(bad_rates)} валют в 0409634 отсутствует обязательный курс ЦБ (cb_rate)!"
                db.log_dq(process_id, "MARKET_RISK_PP", name, "NOT_NULL", "CRITICAL", msg, path.name, "cb_rate", len(bad_rates))
                db.log_step(process_id, "ORCHESTRATOR", "STEP_5_6_DQ", "[5-6] Проверка качества данных (DQ)", "FAILED", (time.perf_counter() - t0) * 1000, total_rows, warnings, msg)
                return False
            continue

        # Стандартная проверка CSV-таблицы с разделителем '$'
        df = pd.read_csv(path, sep=tbl.get("delimiter", "$"), dtype=str, na_values=["", "None", "NULL"])
        total_rows += len(df)

        # 1. Проверка обязательных полей (NOT NULL)
        for col in tbl.get("not_null_columns", []):
            if col not in df.columns:
                continue
            nulls = int(df[col].isna().sum())
            if nulls == len(df) and len(df) > 0:
                msg = f"Столбец '{col}' в '{name}' полностью пустой!"
                db.log_dq(process_id, "ORCHESTRATOR", name, "NOT_NULL", "CRITICAL", msg, path.name, col, nulls)
                db.log_step(process_id, "ORCHESTRATOR", "STEP_5_6_DQ", "[5-6] Проверка качества данных (DQ)", "FAILED", (time.perf_counter() - t0) * 1000, total_rows, warnings, msg)
                return False
            if nulls > 0:
                warnings += 1
                db.log_dq(process_id, "ORCHESTRATOR", name, "NOT_NULL", "WARNING", f"В '{name}.{col}' найдено {nulls} пустых ячеек", path.name, col, nulls)

        # 2. Проверка числовых столбцов
        for col in tbl.get("numeric_columns", []):
            if col not in df.columns:
                continue
            bad_nums = int(pd.to_numeric(df[col].dropna(), errors="coerce").isna().sum())
            if bad_nums > 0:
                msg = f"В числовом поле '{name}.{col}' найдено {bad_nums} текстовых значений!"
                db.log_dq(process_id, "ORCHESTRATOR", name, "DATA_TYPE", "CRITICAL", msg, path.name, col, bad_nums)
                db.log_step(process_id, "ORCHESTRATOR", "STEP_5_6_DQ", "[5-6] Проверка качества данных (DQ)", "FAILED", (time.perf_counter() - t0) * 1000, total_rows, warnings, msg)
                return False

        # 3. Проверка дубликатов первичного ключа (PK)
        pk = [c for c in tbl.get("primary_key", []) if c in df.columns]
        if pk:
            dups = int(df.duplicated(subset=pk).sum())
            if dups > 0:
                warnings += 1
                db.log_dq(process_id, "ORCHESTRATOR", name, "DUPLICATE_PK", "WARNING", f"Найдено {dups} дубликатов по ключу ({', '.join(pk)})", path.name, "+".join(pk), dups)

    status = "WARNING" if warnings else "SUCCESS"
    db.log_step(process_id, "ORCHESTRATOR", "STEP_5_6_DQ", "[5-6] Проверка качества данных (DQ)", status, (time.perf_counter() - t0) * 1000, total_rows, warnings)
    return True
