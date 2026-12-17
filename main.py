#!/usr/bin/env python3
"""
main.py — Единая точка входа в проект:
  1) Веб-дашборд (по умолчанию):  python main.py
  2) Запуск в терминале (CLI):    python main.py --cli --scenario STANDARD
"""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import db
import orchestrator

HTML_PATH = db.BASE_DIR / "index.html"


class DashboardHandler(BaseHTTPRequestHandler):
    """Простейший HTTP-сервер на стандартной библиотеке Python (0 внешних фреймворков)."""

    def log_message(self, fmt: str, *args) -> None:
        # Тихий лог, чтобы не засорять консоль лишними строками на каждый запрос
        pass

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)

        if parsed.path in ("/", "/index.html"):
            html = HTML_PATH.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return

        if parsed.path == "/api/state":
            processes = db.list_processes(30)
            latest = db.get_process_details(processes[0]["process_id"]) if processes else None
            self._send_json({
                "processes": processes,
                "latest": latest,
                "active_locks": orchestrator.get_active_locks(),
            })
            return

        if parsed.path == "/api/process":
            pid = parse_qs(parsed.query).get("id", [""])[0]
            details = db.get_process_details(pid)
            if not details:
                self._send_json({"error": "Процесс не найден"}, status=404)
            else:
                self._send_json(details)
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        data = json.loads(raw or "{}")

        if self.path == "/api/run":
            try:
                res = orchestrator.run_process(
                    target_services=data.get("services", "BOTH"),
                    scenario=data.get("scenario", "STANDARD"),
                    retry_of=data.get("retry_of"),
                    use_orchestrator=bool(data.get("use_orchestrator", True)),
                )
                self._send_json(res)
            except RuntimeError as exc:
                self._send_json({"error": str(exc)}, status=409)
            except Exception as exc:
                self._send_json({"error": f"Внутренняя ошибка: {exc}"}, status=500)
            return

        if self.path == "/api/reset":
            db.reset_db()
            self._send_json({"ok": True})
            return

        self._send_json({"error": "Not found"}, status=404)


def run_cli(services: str, scenario: str, use_orchestrator: bool = True) -> None:
    """Консольный прогон (удобно для быстрой проверки из терминала)."""
    res = orchestrator.run_process(services, scenario, use_orchestrator=use_orchestrator)
    p = res["process"]

    print(f"\n=== ЗАПУСК {p['process_id']} ===")
    print(f"Статус: {p['status']} | Сценарий: {p['scenario']} | Время: {p['duration_ms']} мс")
    print(f"Предупреждений DQ: {p['total_warnings']} | Критичных ошибок: {p['total_errors']} | Превышений лимитов: {p['limit_breaches_count']}")
    print("-" * 92)
    for s in res["steps"]:
        err = f" -> {s['error_message']}" if s.get("error_message") else ""
        print(f"  [{s['service_name']:14}] {s['step_name']:46} | {s['status']:7} ({s['duration_ms']:6.1f} мс, строк: {s['rows_processed']}){err}")
    print("-" * 92)


def main() -> None:
    parser = argparse.ArgumentParser(description="Простой Оркестратор бизнес-процессов (Лимиты + РР 0409634)")
    parser.add_argument("--cli", action="store_true", help="Запустить расчёт один раз в консоли без веб-сервера")
    parser.add_argument("--services", default="BOTH", choices=["BOTH", "LIMITS", "MARKET_RISK_PP"])
    parser.add_argument(
        "--scenario",
        default="STANDARD",
        choices=["STANDARD", "MISSING_FILE", "BAD_DATA", "SERVICE_ERROR", "MISSING_CB_RATE", "LIMITS_ERROR"],
    )
    parser.add_argument("--no-orchestrator", action="store_true", help="Запустить в режиме AS-IS без оркестратора")
    parser.add_argument("--port", type=int, default=8000, help="Порт веб-дашборда (по умолчанию 8000)")
    args = parser.parse_args()

    db.init_db()

    if args.cli:
        run_cli(args.services, args.scenario, use_orchestrator=not args.no_orchestrator)
        return

    ThreadingHTTPServer.allow_reuse_address = True
    server = ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler)
    print(f"Оркестратор запущен! Откройте дашборд в браузере: http://127.0.0.1:{args.port}")
    print("Для остановки нажмите Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
        server.server_close()


if __name__ == "__main__":
    main()
