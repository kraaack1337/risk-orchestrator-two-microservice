"""
services.py — Два расчётных микросервиса в одном простом файле:
1. run_limits()       — Микросервис 1 «Лимиты» (шаги L1–L6, витрина mart_limit_breaches)
2. run_market_risk()  — Микросервис 2 «Оперативный расчёт РР» (шаги R1–R6, форма ЦБ 0409634)
"""

import json
import time
from pathlib import Path

import pandas as pd

import db


def _clean_num(val) -> float | None:
    """Превращает значение ячейки в обычный float (или None, если там пусто / NaN)."""
    if pd.isna(val):
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


# ==============================================================================
# МИКРОСЕРВИС 1: «ЛИМИТЫ» (Шаги L1 -> L2-L3 -> L4-L5 -> L6)
# ==============================================================================
def run_limits(process_id: str, files: dict[str, Path], scenario: str = "STANDARD") -> dict:
    service = "LIMITS"

    # [L1] Загрузка входных CSV сделок, РЕПО, позиций и мер риска
    t0 = time.perf_counter()
    trades = pd.read_csv(files["calypso_trade"], sep="$", low_memory=False)
    repos = pd.read_csv(files["calypso_repo_trades"], sep="$", low_memory=False)
    pos = pd.read_csv(files["calypso_vtb_securities_positions"], sep="$", low_memory=False)
    rm = pd.read_csv(files["calypso_riskmeasure"], sep="$", low_memory=False)
    rmd = pd.read_csv(files["calypso_rmdataitems"], sep="$", low_memory=False)
    loaded_rows = len(trades) + len(repos) + len(pos) + len(rm) + len(rmd)
    db.log_step(process_id, service, "L1_LOAD", "[L1] Загрузка сделок, РЕПО, позиций и рисков", "SUCCESS", (time.perf_counter() - t0) * 1000, loaded_rows)

    # [L2-L3] Раскладка данных: связываем сделки с мерами риска и пишем в stg_calypso_trade
    t0 = time.perf_counter()
    rmd["abs_val"] = pd.to_numeric(rmd["value"], errors="coerce").abs().fillna(0.0)
    risk_by_trade = rmd.groupby(rmd["tradeid"].astype(str))["abs_val"].sum().to_dict()

    stg_rows = []
    unmapped = 0
    for _, r in trades.iterrows():
        tid = str(r["id"])
        has_rm = 1 if tid in risk_by_trade else 0
        unmapped += 0 if has_rm else 1
        stg_rows.append((
            process_id, "calypso_trade", tid, str(r["bookid"]), str(r.get("producttype", "")),
            str(r.get("currency", "")), str(r.get("productcodeisin", "")),
            _clean_num(r.get("currentnotional")) or 0.0, str(r.get("value_date", "")), has_rm,
        ))
    for _, r in repos.iterrows():
        tid = str(r["trade_id"])
        has_rm = 1 if tid in risk_by_trade else 0
        stg_rows.append((
            process_id, "calypso_repo_trades", tid, str(r["book"]), str(r.get("product_type", "")),
            str(r.get("trade_currency", "")), str(r.get("product_code_isin", "")),
            _clean_num(r.get("repo_current_principal")) or 0.0, str(r.get("value_date", "")), has_rm,
        ))

    db.save_rows(
        """INSERT INTO stg_calypso_trade
           (process_id, source_table, trade_id, book_code, product_type, currency, isin, notional, value_date, has_risk_measure)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        stg_rows,
    )

    warnings = 0
    if unmapped > 0:
        warnings = 1
        db.log_dq(process_id, service, "stg.calypso_trade", "REF_INTEGRITY", "WARNING",
                  f"У {unmapped} сделок нет прямой записи в rmdataitems — риск оценён по номиналу и РЕПО", failed_rows=unmapped)
    db.log_step(process_id, service, "L2_L3_LAYOUT", "[L2-L3] Раскладка сделок в staging-слой БД", "WARNING" if warnings else "SUCCESS", (time.perf_counter() - t0) * 1000, len(stg_rows), warnings)

    # [L4-L5] Расчёт риска по торговым книгам и сверка со справочником book_limits.json
    t0 = time.perf_counter()
    if scenario == "LIMITS_ERROR":
        err = "Сбой расчёта на шаге [L4-L5]: в справочнике book_limits.json некорректный нулевой лимит для книги RU_Kondor_LIQ_REPKSU!"
        db.log_dq(process_id, service, "mart_limit_breaches", "CALC_VALIDATION", "CRITICAL", err, column="risk_limit_rub", failed_rows=1)
        db.log_step(process_id, service, "L4_L5_CALC", "[L4-L5] Расчёт риска по книгам и проверка лимитов", "FAILED", (time.perf_counter() - t0) * 1000, 0, 0, err)
        return {"service": service, "status": "FAILED", "error": err}

    limits_cfg = json.loads(db.LIMITS_PATH.read_text(encoding="utf-8"))["books"]

    repos["val"] = pd.to_numeric(repos["repo_current_principal"], errors="coerce").abs().fillna(0.0)
    pos["val"] = pd.to_numeric(pos["vtb_nominal"], errors="coerce").abs().fillna(0.0)
    trades["rm_val"] = trades["id"].astype(str).map(risk_by_trade).fillna(0.0)

    repo_sum = repos.groupby(repos["book"].astype(str))["val"].sum().to_dict()
    repo_cnt = repos["book"].astype(str).value_counts().to_dict()
    pos_sum = pos.groupby(pos["book"].astype(str))["val"].sum().to_dict()
    pos_cnt = pos["book"].astype(str).value_counts().to_dict()
    tr_cnt = trades["bookid"].astype(str).value_counts().to_dict()
    tr_rm = trades.groupby(trades["bookid"].astype(str))["rm_val"].sum().to_dict()

    mart_rows = []
    breaches = 0
    ts = db.now_str()
    for b in limits_cfg:
        code = str(b["book_code"])
        limit_rub = float(b["risk_limit_rub"])
        t_c = int(tr_cnt.get(code, 0))
        r_c = int(repo_cnt.get(code, 0))
        p_c = int(pos_cnt.get(code, 0))

        direct_rm = float(tr_rm.get(code, 0.0)) * 95.0  # перевод USD-мер риска в рубли
        weighted_exp = float(repo_sum.get(code, 0.0)) + 0.05 * float(pos_sum.get(code, 0.0))
        if direct_rm == 0 and weighted_exp == 0 and t_c > 0:
            weighted_exp = t_c * 750_000.0  # базовая оценка для кэш-сделок без номинала

        total_risk = round(direct_rm + weighted_exp, 2)
        util_prc = round((total_risk / limit_rub) * 100.0, 2) if limit_rub > 0 else 0.0

        if util_prc > 100.0:
            st = "LIMIT_BREACH"
            breaches += 1
        elif util_prc >= float(b.get("warning_threshold_prc", 85.0)):
            st = "WARNING"
        else:
            st = "OK"

        mart_rows.append((
            process_id, code, b["business_unit"], t_c, r_c, p_c,
            round(direct_rm, 2), round(weighted_exp, 2), total_risk, limit_rub, util_prc, st, ts,
        ))

    db.save_rows(
        """INSERT INTO mart_limit_breaches
           (process_id, book_code, business_unit, trades_count, repos_count, positions_count,
            direct_risk_measure_rub, weighted_exposure_rub, total_risk_rub, risk_limit_rub,
            utilization_prc, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        mart_rows,
    )
    if breaches > 0:
        db.log_dq(process_id, service, "mart_limit_breaches", "LIMIT_BREACH", "WARNING",
                  f"Превышен лимит рыночного риска по {breaches} торговым книгам!", failed_rows=breaches)
    db.log_step(process_id, service, "L4_L5_CALC", "[L4-L5] Расчёт риска по книгам и проверка лимитов", "WARNING" if breaches else "SUCCESS", (time.perf_counter() - t0) * 1000, len(mart_rows), 1 if breaches else 0)

    # [L6] Отчёт оркестратору
    db.log_step(process_id, service, "L6_REPORT", "[L6] Сохранение витрины и отправка статуса", "SUCCESS", 0.5, len(mart_rows))
    return {"service": service, "status": "SUCCESS", "books": len(mart_rows), "breaches": breaches}


# ==============================================================================
# МИКРОСЕРВИС 2: «ОПЕРАТИВНЫЙ РАСЧЁТ РР» (Шаги R1 -> R2-R3 -> R4-R5 -> R6)
# ==============================================================================
def run_market_risk(process_id: str, files: dict[str, Path], scenario: str = "STANDARD") -> dict:
    service = "MARKET_RISK_PP"

    # [R1] Загрузка общих позиций, рыночных кривых, справочников Cbonds и образца 0409634
    t0 = time.perf_counter()
    pos = pd.read_csv(files["calypso_vtb_securities_positions"], sep="$", low_memory=False)
    curves = pd.read_csv(files["calypso_marketdataexportreport_vtb_allcurvesquotes"], sep="$", low_memory=False)
    bonds = pd.read_csv(files["cbonds_emissions"], sep="$", low_memory=False)
    stocks = pd.read_csv(files["cbonds_stocks"], sep="$", low_memory=False)
    f634 = pd.read_excel(files["v_0409634_v1"])
    loaded_rows = len(pos) + len(curves) + len(bonds) + len(stocks) + len(f634)
    db.log_step(process_id, service, "R1_LOAD", "[R1] Загрузка позиций, кривых и Cbonds", "SUCCESS", (time.perf_counter() - t0) * 1000, loaded_rows)

    # [R2-R3] Раскладка: связываем позиции со справочниками облигаций и акций по ISIN
    t0 = time.perf_counter()
    known_isins = set(bonds["isin_code"].dropna().astype(str)) | set(stocks["isin"].dropna().astype(str).str.replace("NEW", "", regex=False))
    pos["clean_isin"] = pos["product_code_isin"].fillna("").astype(str)
    pos["in_cbonds"] = pos["clean_isin"].isin(known_isins)

    pos_by_cur = pos["trade_currency"].astype(str).value_counts().to_dict()
    cbonds_by_cur = pos[pos["in_cbonds"]]["trade_currency"].astype(str).value_counts().to_dict()
    matched_total = int(pos["in_cbonds"].sum())
    db.log_step(process_id, service, "R2_R3_LAYOUT", "[R2-R3] Мэппинг бумаг по ISIN и группировка по валютам", "SUCCESS", (time.perf_counter() - t0) * 1000, len(pos))

    # [R4-R5] Расчёт и валидация формы ЦБ 0409634 (витрина mart_v_0409634_v1)
    t0 = time.perf_counter()
    if scenario == "SERVICE_ERROR":
        err = "Сбой расчёта на шаге [R5]: итоговые строки NET / GROSS содержат NaN (нарушено контрольное соотношение ЦБ)!"
        db.log_dq(process_id, service, "v_0409634_v1", "CALC_VALIDATION", "CRITICAL", err, column="ovp_total_cap_prc", failed_rows=2)
        db.log_step(process_id, service, "R4_R5_CALC_0409634", "[R4-R5] Расчёт и контроль формы ЦБ 0409634", "FAILED", (time.perf_counter() - t0) * 1000, 0, 0, err)
        return {"service": service, "status": "FAILED", "error": err}

    mart_rows = []
    ovp_breaches = 0
    ts = db.now_str()
    for _, r in f634.iterrows():
        cur = str(r["cur_name"])
        bal_prc = _clean_num(r.get("bal_total_cap_prc"))
        bal_lim = _clean_num(r.get("bal_total_limit"))
        ovp_prc = _clean_num(r.get("ovp_total_cap_prc"))
        ovp_lim = _clean_num(r.get("ovp_total_limit"))

        is_bal_b = 1 if (bal_prc is not None and bal_lim is not None and bal_prc > bal_lim) else 0
        is_ovp_b = 1 if (ovp_prc is not None and ovp_lim is not None and ovp_prc > ovp_lim) else 0
        if is_bal_b or is_ovp_b:
            ovp_breaches += 1

        adb_val = _clean_num(r.get("adb_id"))
        mart_rows.append((
            process_id, int(adb_val) if adb_val is not None else None,
            str(r["pos_date"])[:10], cur, str(r["cur_code"]),
            _clean_num(r.get("cb_rate")), _clean_num(r.get("balance_position_cur")),
            _clean_num(r.get("deriv_position_cur")), _clean_num(r.get("reserve_position_cur")),
            bal_prc, bal_lim, _clean_num(r.get("urg_pfi_curr")), _clean_num(r.get("urg_other_curr")),
            _clean_num(r.get("urg_h_risk_curr")), _clean_num(r.get("urg_insgn_curr")),
            ovp_prc, ovp_lim, _clean_num(r.get("capital")), _clean_num(r.get("ovp_own_cap_curr")),
            int(pos_by_cur.get(cur, 0)), int(cbonds_by_cur.get(cur, 0)),
            is_bal_b, is_ovp_b, ts,
        ))

    db.save_rows(
        """INSERT INTO mart_v_0409634_v1
           (process_id, adb_id, pos_date, cur_name, cur_code, cb_rate, balance_position_cur,
            deriv_position_cur, reserve_position_cur, bal_total_cap_prc, bal_total_limit,
            urg_pfi_curr, urg_other_curr, urg_h_risk_curr, urg_insgn_curr,
            ovp_total_cap_prc, ovp_total_limit, capital, ovp_own_cap_curr,
            positions_matched_count, cbonds_matched_count, is_bal_breach, is_ovp_breach, insertdate)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        mart_rows,
    )
    if ovp_breaches > 0:
        db.log_dq(process_id, service, "mart_v_0409634_v1", "LIMIT_BREACH", "WARNING",
                  f"В форме 0409634 выявлено {ovp_breaches} валют с превышением лимита ОВП (>10% или >50% капитала)", failed_rows=ovp_breaches)
    db.log_step(process_id, service, "R4_R5_CALC_0409634", "[R4-R5] Расчёт и контроль формы ЦБ 0409634", "WARNING" if ovp_breaches else "SUCCESS", (time.perf_counter() - t0) * 1000, len(mart_rows), 1 if ovp_breaches else 0)

    # [R6] Отчёт оркестратору
    db.log_step(process_id, service, "R6_REPORT", "[R6] Сохранение витрины 0409634 и отправка статуса", "SUCCESS", 0.5, len(mart_rows))
    return {"service": service, "status": "SUCCESS", "rows": len(mart_rows), "matched_cbonds": matched_total, "ovp_breaches": ovp_breaches}
