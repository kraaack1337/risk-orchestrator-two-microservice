-- ============================================================================
-- Схема базы данных Оркестратора бизнес-процессов («Лимиты» и «Оперативный РР»)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- 1. Таблица запусков оркестратора (сквозной process_id)
CREATE TABLE IF NOT EXISTS processes (
    process_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    duration_ms REAL DEFAULT 0.0,
    status TEXT NOT NULL CHECK (status IN ('STARTED', 'RUNNING', 'SUCCESS', 'WARNING', 'FAILED')),
    target_services TEXT NOT NULL DEFAULT 'BOTH',
    scenario TEXT NOT NULL DEFAULT 'STANDARD',
    retry_of_process_id TEXT,
    total_warnings INTEGER DEFAULT 0,
    total_errors INTEGER DEFAULT 0,
    limit_breaches_count INTEGER DEFAULT 0,
    summary_json TEXT,
    FOREIGN KEY (retry_of_process_id) REFERENCES processes(process_id)
);

-- 2. Таблица шагов выполнения (телеметрия оркестратора и микросервисов по process_id)
CREATE TABLE IF NOT EXISTS step_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    service_name TEXT NOT NULL CHECK (service_name IN ('ORCHESTRATOR', 'LIMITS', 'MARKET_RISK_PP')),
    step_code TEXT NOT NULL,
    step_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('STARTED', 'RUNNING', 'SUCCESS', 'WARNING', 'FAILED', 'SKIPPED')),
    started_at TEXT NOT NULL,
    finished_at TEXT,
    duration_ms REAL DEFAULT 0.0,
    rows_processed INTEGER DEFAULT 0,
    warning_count INTEGER DEFAULT 0,
    error_message TEXT,
    details_json TEXT,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

CREATE INDEX IF NOT EXISTS idx_step_logs_process_id ON step_logs(process_id);

-- 3. Таблица ошибок и предупреждений качества данных (Data Quality & Бизнес-инциденты)
CREATE TABLE IF NOT EXISTS dq_errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    service_name TEXT NOT NULL,
    table_name TEXT NOT NULL,
    file_name TEXT,
    column_name TEXT,
    rule_type TEXT NOT NULL CHECK (rule_type IN (
        'FILE_MISSING',
        'FILE_ALIAS_RESOLVED',
        'NOT_NULL',
        'CONDITIONAL_NULL_ALLOWED',
        'DATA_TYPE',
        'DUPLICATE_PK',
        'STALE_DATE',
        'REF_INTEGRITY',
        'LIMIT_BREACH',
        'CALC_VALIDATION'
    )),
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    failed_rows_count INTEGER DEFAULT 0,
    sample_values TEXT,
    description TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

CREATE INDEX IF NOT EXISTS idx_dq_errors_process_id ON dq_errors(process_id);

-- ============================================================================
-- 4. Промежуточные таблицы (Staging-слой микросервиса «Лимиты» из Книга1.xlsx)
-- ============================================================================

-- 4.1. stg.calypso_trade (унифицированный слой сделок и РЕПО)
CREATE TABLE IF NOT EXISTS stg_calypso_trade (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    source_table TEXT NOT NULL,
    trade_id TEXT NOT NULL,
    book_code TEXT NOT NULL,
    product_type TEXT,
    currency TEXT,
    isin TEXT,
    notional REAL DEFAULT 0.0,
    value_date TEXT,
    has_risk_measure INTEGER DEFAULT 0,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

-- 4.2. stg.calypso_riskmeasure.rmmktdata
CREATE TABLE IF NOT EXISTS stg_calypso_riskmeasure_rmmktdata (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    element_id TEXT NOT NULL,
    risk_measure TEXT NOT NULL,
    report_code TEXT,
    rm_mkt_data TEXT,
    element_name TEXT,
    oper_date TEXT,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

-- 4.3. stg.calypso_riskmeasure.productcurrency
CREATE TABLE IF NOT EXISTS stg_calypso_riskmeasure_productcurrency (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    trade_id TEXT NOT NULL,
    book_code TEXT,
    element_id TEXT NOT NULL,
    risk_measure TEXT,
    product_currency TEXT,
    risk_currency TEXT,
    risk_value REAL DEFAULT 0.0,
    is_mapped INTEGER DEFAULT 0,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

-- 4.4. stg.calypso_riskmeasure.rmunderlying
CREATE TABLE IF NOT EXISTS stg_calypso_riskmeasure_rmunderlying (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    element_id TEXT NOT NULL,
    rm_underlying TEXT,
    risk_measure TEXT,
    risk_currency TEXT,
    total_abs_risk_value REAL DEFAULT 0.0,
    items_count INTEGER DEFAULT 0,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

-- ============================================================================
-- 5. Выходные витрины микросервисов
-- ============================================================================

-- 5.1. Витрина контроля лимитов по торговым книгам (Микросервис 1 «Лимиты»)
CREATE TABLE IF NOT EXISTS mart_limit_breaches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    book_code TEXT NOT NULL,
    business_unit TEXT,
    trades_count INTEGER DEFAULT 0,
    repos_count INTEGER DEFAULT 0,
    positions_count INTEGER DEFAULT 0,
    direct_risk_measure_rub REAL DEFAULT 0.0,
    weighted_exposure_rub REAL DEFAULT 0.0,
    total_risk_rub REAL DEFAULT 0.0,
    risk_limit_rub REAL NOT NULL,
    utilization_prc REAL NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('OK', 'WARNING', 'LIMIT_BREACH')),
    created_at TEXT NOT NULL,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);

-- 5.2. Витрина v_0409634_v1 — Форма ЦБ 0409634 по ОВП (Микросервис 2 «Оперативный расчет РР»)
CREATE TABLE IF NOT EXISTS mart_v_0409634_v1 (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    process_id TEXT NOT NULL,
    adb_id INTEGER,
    pos_date TEXT NOT NULL,
    cur_name TEXT NOT NULL,
    cur_code TEXT NOT NULL,
    cb_rate REAL,
    balance_position_cur REAL,
    deriv_position_cur REAL,
    reserve_position_cur REAL,
    bal_total_cap_prc REAL,
    bal_total_limit REAL,
    urg_pfi_curr REAL,
    urg_other_curr REAL,
    urg_h_risk_curr REAL,
    urg_insgn_curr REAL,
    ovp_total_cap_prc REAL,
    ovp_total_limit REAL,
    capital REAL,
    ovp_own_cap_curr REAL,
    positions_matched_count INTEGER DEFAULT 0,
    cbonds_matched_count INTEGER DEFAULT 0,
    is_bal_breach INTEGER DEFAULT 0,
    is_ovp_breach INTEGER DEFAULT 0,
    insertdate TEXT NOT NULL,
    FOREIGN KEY (process_id) REFERENCES processes(process_id)
);
