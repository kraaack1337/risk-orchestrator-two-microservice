-- ============================================================================
-- Типовые SQL/ETL-скрипты обновления статусов и мониторинга по сквозному process_id
-- ============================================================================

-- 1. Регистрация старта процесса в Оркестраторе (Шаг [2] BPMN)
-- INSERT INTO processes (process_id, started_at, status, target_services, scenario)
-- VALUES (:process_id, :started_at, 'STARTED', :target_services, :scenario);

-- 2. Регистрация старта шага микросервиса или оркестратора
-- INSERT INTO step_logs (process_id, service_name, step_code, step_name, status, started_at)
-- VALUES (:process_id, :service_name, :step_code, :step_name, 'RUNNING', :started_at);

-- 3. Завершение шага с фиксацией времени выполнения (duration_ms), числа строк и предупреждений
-- UPDATE step_logs
-- SET status = :status,
--     finished_at = :finished_at,
--     duration_ms = :duration_ms,
--     rows_processed = :rows_processed,
--     warning_count = :warning_count,
--     error_message = :error_message,
--     details_json = :details_json
-- WHERE id = :step_id AND process_id = :process_id;

-- 4. Финализация процесса и автоматический подсчет агрегатов по сквозному process_id (Шаг [10] BPMN)
-- UPDATE processes
-- SET status = :final_status,
--     finished_at = :finished_at,
--     duration_ms = :duration_ms,
--     total_warnings = (
--         SELECT COUNT(*) FROM dq_errors
--         WHERE process_id = :process_id AND severity = 'WARNING'
--     ),
--     total_errors = (
--         SELECT COUNT(*) FROM dq_errors
--         WHERE process_id = :process_id AND severity = 'CRITICAL'
--     ),
--     limit_breaches_count = (
--         SELECT COUNT(*) FROM mart_limit_breaches
--         WHERE process_id = :process_id AND status = 'LIMIT_BREACH'
--     ),
--     summary_json = :summary_json
-- WHERE process_id = :process_id;

-- 5. Аналитический запрос для Дашборда (Шаг [11] BPMN): полная цепочка шагов по process_id
SELECT
    p.process_id,
    p.status AS process_status,
    p.duration_ms AS total_duration_ms,
    s.service_name,
    s.step_code,
    s.step_name,
    s.status AS step_status,
    s.duration_ms AS step_duration_ms,
    s.rows_processed,
    s.warning_count,
    s.error_message
FROM processes p
JOIN step_logs s ON p.process_id = s.process_id
ORDER BY p.started_at DESC, s.id ASC;
