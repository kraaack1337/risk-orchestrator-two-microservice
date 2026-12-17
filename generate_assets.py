#!/usr/bin/env python3
"""
Генератор визуальных ассетов для презентации (папка assets/):
1. Чистая горизонтальная векторная BPMN-диаграмма (SVG -> PNG 300 DPI) в палитре STYLE_GUIDE.md.
2. Автоматическая съёмка 7 скриншотов живого веб-дашборда через Playwright (1440x900, scale=2).
"""

import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"


def build_bpmn_svg() -> Path:
    """Создаёт строго горизонтальную BPMN 2.0 схему на белом фоне по STYLE_GUIDE.md."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    svg_path = ASSETS_DIR / "bpmn_horizontal.svg"

    svg = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="3200" height="1280" viewBox="0 0 1600 640">
  <defs>
    <style>
      .bg { fill: #FFFFFF; }
      .zone { fill: #FFFFFF; stroke: #D9DDD7; stroke-width: 1.5; }
      .zone-hdr { fill: #F5F6F4; stroke: #D9DDD7; stroke-width: 1.5; }
      .swim-div { stroke: #D9DDD7; stroke-width: 1.2; stroke-dasharray: 5,4; }
      .hdr-txt { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 13px; font-weight: bold; fill: #1B4332; letter-spacing: 0.3px; }
      .lane-lbl { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 12.5px; font-weight: bold; fill: #1B4332; }
      .task { fill: #FFFFFF; stroke: #1A1A1A; stroke-width: 1.5; }
      .task-orch { fill: #FFFFFF; stroke: #1B4332; stroke-width: 1.6; }
      .task-warn { fill: #FFFBEB; stroke: #B45309; stroke-width: 1.5; }
      .task-err { fill: #FEF2F2; stroke: #B91C1C; stroke-width: 1.5; }
      .task-ok { fill: #ECFDF5; stroke: #1B6B46; stroke-width: 1.6; }
      .shared-box { fill: #F5F6F4; stroke: #1B4332; stroke-width: 1.3; stroke-dasharray: 4,3; }
      .gw { fill: #FFFFFF; stroke: #1B4332; stroke-width: 1.8; }
      .gw-warn { fill: #FFFFFF; stroke: #B45309; stroke-width: 1.8; }
      .t-code { font-family: 'DejaVu Sans Mono', monospace; font-size: 11px; font-weight: bold; fill: #1B4332; }
      .t-code-w { font-family: 'DejaVu Sans Mono', monospace; font-size: 11px; font-weight: bold; fill: #B45309; }
      .t-code-e { font-family: 'DejaVu Sans Mono', monospace; font-size: 11px; font-weight: bold; fill: #B91C1C; }
      .t-main { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 12px; fill: #1A1A1A; }
      .t-sub { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 11px; fill: #595959; }
      .t-mono { font-family: 'DejaVu Sans Mono', monospace; font-size: 10.5px; fill: #1A1A1A; }
      .edge { fill: none; stroke: #1A1A1A; stroke-width: 1.5; marker-end: url(#arrow); }
      .edge-green { fill: none; stroke: #1B4332; stroke-width: 1.6; marker-end: url(#arrow-green); }
      .edge-warn { fill: none; stroke: #B45309; stroke-width: 1.4; marker-end: url(#arrow-warn); }
      .edge-err { fill: none; stroke: #B91C1C; stroke-width: 1.4; marker-end: url(#arrow-err); }
      .edge-dash { fill: none; stroke: #1B4332; stroke-width: 1.3; stroke-dasharray: 5,3; marker-end: url(#arrow-green); }
      .lbl-yes { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 11px; font-weight: bold; fill: #1B6B46; }
      .lbl-no { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 11px; font-weight: bold; fill: #B91C1C; }
      .lbl-warn { font-family: 'Liberation Sans', Arial, sans-serif; font-size: 11px; font-weight: bold; fill: #B45309; }
      .gw-sym { font-family: 'DejaVu Sans Mono', monospace; font-size: 17px; font-weight: bold; fill: #1B4332; text-anchor: middle; dominant-baseline: central; }
    </style>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#1A1A1A"/>
    </marker>
    <marker id="arrow-green" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#1B4332"/>
    </marker>
    <marker id="arrow-warn" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#B45309"/>
    </marker>
    <marker id="arrow-err" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
      <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#B91C1C"/>
    </marker>
  </defs>

  <rect class="bg" x="0" y="0" width="1600" height="640"/>

  <!-- ================= ЭТАП 1: ЯДРО ОРКЕСТРАТОРА (ВХОДНОЙ КОНТРОЛЬ) ================= -->
  <rect class="zone" x="16" y="16" width="608" height="608" rx="3"/>
  <rect class="zone-hdr" x="16" y="16" width="608" height="34" rx="3"/>
  <text class="hdr-txt" x="30" y="38">ЭТАП 1. ЯДРО ОРКЕСТРАТОРА — ВХОДНОЙ КОНТРОЛЬ [1–7]</text>

  <!-- [1] Старт -->
  <circle cx="48" cy="246" r="17" fill="#ECFDF5" stroke="#1B4332" stroke-width="2.2"/>
  <text class="t-code" x="48" y="250" text-anchor="middle">[1]</text>
  <text class="t-sub" x="48" y="280" text-anchor="middle">Старт UI</text>

  <!-- [2] Генерация process_id -->
  <rect class="task-orch" x="84" y="212" width="122" height="68" rx="3"/>
  <text class="t-code" x="92" y="231">[2] Старт ядра</text>
  <text class="t-main" x="92" y="248">Генерация UUID</text>
  <text class="t-mono" x="92" y="265">process_id</text>
  <line class="edge" x1="65" y1="246" x2="84" y2="246"/>

  <!-- [3] Поиск файлов и алиасов -->
  <rect class="task-orch" x="224" y="212" width="118" height="68" rx="3"/>
  <text class="t-code" x="232" y="231">[3] Поиск CSV</text>
  <text class="t-main" x="232" y="248">Реестр алиасов</text>
  <text class="t-sub" x="232" y="265">свежий срез</text>
  <line class="edge" x1="206" y1="246" x2="224" y2="246"/>

  <!-- [4] Шлюз: Все файлы найдены? -->
  <polygon class="gw" points="384,222 408,246 384,270 360,246"/>
  <text class="gw-sym" x="384" y="246">×</text>
  <text class="t-code" x="384" y="210" text-anchor="middle">[4] Файлы?</text>
  <line class="edge" x1="342" y1="246" x2="360" y2="246"/>

  <!-- Шлюз критичности (вниз от [4]) -->
  <polygon class="gw-warn" points="384,346 408,370 384,394 360,370"/>
  <text class="gw-sym" x="384" y="370" style="fill:#B45309">?</text>
  <text class="t-sub" x="350" y="366" text-anchor="end">Критичный</text>
  <text class="t-sub" x="350" y="380" text-anchor="end">файл?</text>
  <line class="edge-warn" x1="384" y1="270" x2="384" y2="346"/>
  <text class="lbl-no" x="392" y="310">Нет</text>

  <!-- Ветка Некритичный -> Заглушка WARNING -->
  <rect class="task-warn" x="444" y="340" width="164" height="60" rx="3"/>
  <text class="t-code-w" x="452" y="359">WARNING · Заглушка</text>
  <text class="t-main" x="452" y="376">Подключение эталона</text>
  <text class="t-mono" x="452" y="391">cmdtycurvesund_stub</text>
  <line class="edge-warn" x1="408" y1="370" x2="444" y2="370"/>
  <text class="lbl-warn" x="415" y="362">Нет</text>

  <!-- Ветка Критичный -> FAILED стоп -->
  <rect class="task-err" x="224" y="454" width="174" height="58" rx="3"/>
  <text class="t-code-e" x="234" y="473">FAILED · Стоп [3–4]</text>
  <text class="t-main" x="234" y="490">Нет обязательного CSV</text>
  <text class="t-sub" x="234" y="504">блокировка запуска МС</text>
  <path class="edge-err" d="M 384,394 L 384,428 L 311,428 L 311,454"/>
  <text class="lbl-no" x="392" y="418">Да</text>

  <!-- [5] Проверка качества данных (DQ) -->
  <rect class="task-orch" x="448" y="212" width="160" height="68" rx="3"/>
  <text class="t-code" x="456" y="231">[5] Контроль DQ</text>
  <text class="t-main" x="456" y="248">Типы, PK, даты, курсы</text>
  <text class="t-sub" x="456" y="265">условный NOT NULL</text>
  <line class="edge-green" x1="408" y1="246" x2="448" y2="246"/>
  <text class="lbl-yes" x="418" y="238">Да</text>
  <!-- Возврат от заглушки в [5] -->
  <path class="edge-warn" d="M 526,340 L 526,280"/>

  <!-- [6] Шлюз: Данные валидны? -->
  <polygon class="gw" points="528,118 552,142 528,166 504,142"/>
  <text class="gw-sym" x="528" y="142">×</text>
  <text class="t-code" x="528" y="106" text-anchor="middle">[6] DQ валидны?</text>
  <line class="edge" x1="528" y1="212" x2="528" y2="166"/>

  <!-- Ошибка DQ (влево от [6]) -->
  <rect class="task-err" x="224" y="113" width="202" height="58" rx="3"/>
  <text class="t-code-e" x="234" y="132">FAILED · Ошибка DQ [5–6]</text>
  <text class="t-main" x="234" y="149">Битый тип / пустой курс ЦБ</text>
  <text class="t-sub" x="234" y="163">расчёты не запускаются</text>
  <line class="edge-err" x1="504" y1="142" x2="426" y2="142"/>
  <text class="lbl-no" x="458" y="134">Нет</text>

  <!-- ================= ЭТАП 2: ПАРАЛЛЕЛЬНЫЙ РАСЧЁТ МИКРОСЕРВИСОВ ================= -->
  <rect class="zone" x="640" y="16" width="562" height="608" rx="3"/>
  <rect class="zone-hdr" x="640" y="16" width="562" height="34" rx="3"/>
  <text class="hdr-txt" x="654" y="38">ЭТАП 2. ПАРАЛЛЕЛЬНОЕ ИСПОЛНЕНИЕ МИКРОСЕРВИСОВ (process_id)</text>

  <!-- Разделитель двух дорожек -->
  <line class="swim-div" x1="640" y1="330" x2="1202" y2="330"/>

  <!-- [7] Параллельный шлюз FORK (+) -->
  <polygon class="gw" points="676,222 700,246 676,270 652,246"/>
  <text class="gw-sym" x="676" y="246">+</text>
  <text class="t-code" x="676" y="288" text-anchor="middle">[7] Паралл.</text>
  <text class="t-sub" x="676" y="302" text-anchor="middle">запуск</text>
  <path class="edge-green" d="M 552,142 L 676,142 L 676,222"/>
  <text class="lbl-yes" x="566" y="134">Да</text>

  <!-- ДОРОЖКА 2А: МС-1 «ЛИМИТЫ» -->
  <text class="lane-lbl" x="720" y="76">КОНТУР А — МИКРОСЕРВИС 1 «ЛИМИТЫ» [L1–L6]</text>

  <rect class="task" x="720" y="94" width="136" height="72" rx="3"/>
  <text class="t-code" x="728" y="113">[L1] Загрузка CSV</text>
  <text class="t-main" x="728" y="130">Сделки, РЕПО,</text>
  <text class="t-sub" x="728" y="147">позиции (6 785 стр.)</text>

  <rect class="task" x="874" y="94" width="146" height="72" rx="3"/>
  <text class="t-code" x="882" y="113">[L2–L3] Раскладка</text>
  <text class="t-main" x="882" y="130">Связь с рисками</text>
  <text class="t-mono" x="882" y="147">stg_calypso_trade</text>

  <rect class="task-ok" x="1038" y="94" width="148" height="72" rx="3"/>
  <text class="t-code" x="1046" y="113">[L4–L6] Расчёт книг</text>
  <text class="t-main" x="1046" y="130">Сверка 11 лимитов</text>
  <text class="t-mono" x="1046" y="147">mart_limit_breaches</text>

  <path class="edge-green" d="M 700,246 L 706,246 L 706,130 L 720,130"/>
  <line class="edge" x1="856" y1="130" x2="874" y2="130"/>
  <line class="edge" x1="1020" y1="130" x2="1038" y2="130"/>

  <!-- Алерт LIMIT_BREACH в Лимитах -->
  <rect class="task-warn" x="1038" y="186" width="148" height="44" rx="3"/>
  <text class="t-code-w" x="1046" y="204">LIMIT_BREACH / WARN</text>
  <text class="t-sub" x="1046" y="220">4 книги &gt; 100% лимита</text>
  <line class="edge-warn" x1="1112" y1="166" x2="1112" y2="186"/>

  <!-- ОБЩАЯ ТАБЛИЦА ПЕРЕСЕЧЕНИЯ -->
  <rect class="shared-box" x="734" y="260" width="286" height="50" rx="3"/>
  <text class="t-code" x="877" y="279" text-anchor="middle">ОБЩАЯ ТАБЛИЦА (SHARED READ · 1 948 строк)</text>
  <text class="t-mono" x="877" y="297" text-anchor="middle">calypso_vtb_securities_positions</text>
  <line class="edge-dash" x1="788" y1="260" x2="788" y2="166"/>
  <line class="edge-dash" x1="788" y1="310" x2="788" y2="396"/>

  <!-- ДОРОЖКА 2Б: МС-2 «ОПЕРАТИВНЫЙ РР (0409634)» -->
  <text class="lane-lbl" x="720" y="358">КОНТУР Б — МИКРОСЕРВИС 2 «ОПЕРАТИВНЫЙ РАСЧЁТ РР» [R1–R6]</text>

  <rect class="task" x="720" y="396" width="136" height="72" rx="3"/>
  <text class="t-code" x="728" y="415">[R1] Загрузка</text>
  <text class="t-main" x="728" y="432">Позиции, кривые,</text>
  <text class="t-sub" x="728" y="449">Cbonds (4 631 стр.)</text>

  <rect class="task" x="874" y="396" width="146" height="72" rx="3"/>
  <text class="t-code" x="882" y="415">[R2–R3] Мэппинг</text>
  <text class="t-main" x="882" y="432">Очистка ISIN (NEW)</text>
  <text class="t-sub" x="882" y="449">свод по валютам</text>

  <rect class="task-ok" x="1038" y="396" width="148" height="72" rx="3"/>
  <text class="t-code" x="1046" y="415">[R4–R6] Форма ЦБ</text>
  <text class="t-main" x="1046" y="432">54 строки + NET/GROSS</text>
  <text class="t-mono" x="1046" y="449">mart_v_0409634_v1</text>

  <path class="edge-green" d="M 700,246 L 706,246 L 706,432 L 720,432"/>
  <line class="edge" x1="856" y1="432" x2="874" y2="432"/>
  <line class="edge" x1="1020" y1="432" x2="1038" y2="432"/>

  <!-- Контроль нормативов ОВП -->
  <rect class="task-warn" x="1032" y="488" width="160" height="44" rx="3"/>
  <text class="t-code-w" x="1040" y="506">КОНТРОЛЬ ОВП ЦБ</text>
  <text class="t-sub" x="1040" y="522">Баланс ≤ 50% · ОВП ≤ 10%</text>
  <line class="edge-warn" x1="1112" y1="468" x2="1112" y2="488"/>

  <!-- ================= ЭТАП 3: СИНХРОНИЗАЦИЯ И ФИНАЛИЗАЦИЯ ================= -->
  <rect class="zone" x="1220" y="16" width="364" height="608" rx="3"/>
  <rect class="zone-hdr" x="1220" y="16" width="364" height="34" rx="3"/>
  <text class="hdr-txt" x="1234" y="38">ЭТАП 3. СИНХРОНИЗАЦИЯ И ДАШБОРД [8–12]</text>

  <!-- [8] Барьер синхронизации JOIN (+) -->
  <polygon class="gw" points="1264,222 1288,246 1264,270 1240,246"/>
  <text class="gw-sym" x="1264" y="246">+</text>
  <text class="t-code" x="1264" y="290" text-anchor="middle">[8] Синхр.</text>

  <path class="edge-green" d="M 1186,130 L 1226,130 L 1226,246 L 1240,246"/>
  <path class="edge-green" d="M 1186,432 L 1226,432 L 1226,246 L 1240,246"/>

  <!-- [9] Шлюз: Оба сервиса успешны? -->
  <polygon class="gw" points="1344,222 1368,246 1344,270 1320,246"/>
  <text class="gw-sym" x="1344" y="246">×</text>
  <text class="t-code" x="1334" y="208" text-anchor="end">[9] Оба ОК?</text>
  <line class="edge" x1="1288" y1="246" x2="1320" y2="246"/>

  <!-- Ветка Да -> [10] SQL Финализация -> [11] Дашборд -> [12] Конец -->
  <rect class="task-ok" x="1396" y="110" width="170" height="68" rx="3"/>
  <text class="t-code" x="1405" y="129">[10] SQL-финализация</text>
  <text class="t-main" x="1405" y="146">Агрегация метрик БД</text>
  <text class="t-mono" x="1405" y="163">status = SUCCESS</text>
  <path class="edge-green" d="M 1344,222 L 1344,144 L 1396,144"/>
  <text class="lbl-yes" x="1352" y="186">Да</text>

  <rect class="task-orch" x="1396" y="204" width="170" height="68" rx="3"/>
  <text class="t-code" x="1405" y="223">[11] Веб-дашборд UI</text>
  <text class="t-main" x="1405" y="240">Waterfall-трассировка,</text>
  <text class="t-sub" x="1405" y="257">журнал DQ и 2 витрины</text>
  <line class="edge-green" x1="1481" y1="178" x2="1481" y2="204"/>

  <!-- [12] Конец Успешно -->
  <circle cx="1481" cy="320" r="17" fill="#ECFDF5" stroke="#1B6B46" stroke-width="3.8"/>
  <text class="t-code" x="1481" y="324" text-anchor="middle">[12]</text>
  <text class="t-sub" x="1481" y="352" text-anchor="middle">Завершено успешно</text>
  <line class="edge-green" x1="1481" y1="272" x2="1481" y2="303"/>

  <!-- Ветка Нет (сбой сервиса) -> Лог FAILED + Retry -->
  <rect class="task-err" x="1296" y="410" width="270" height="76" rx="3"/>
  <text class="t-code-e" x="1306" y="429">FAILED · Локализация сбоя</text>
  <text class="t-main" x="1306" y="447">Подсветка упавшего шага в Waterfall</text>
  <text class="t-mono" x="1306" y="466">Retry -&gt; retry_of_process_id</text>
  <line class="edge-err" x1="1344" y1="270" x2="1344" y2="410"/>
  <text class="lbl-no" x="1352" y="345">Нет</text>

  <!-- Обратная дуга Retry к шагу [2] (чисто под всеми блоками на y=578) -->
  <path class="edge-dash" d="M 1431,486 L 1431,578 L 145,578 L 145,280"/>
  <text class="t-code" x="788" y="598" text-anchor="middle">Повторный запуск (Retry) с новым сквозным process_id и ссылкой retry_of_process_id</text>
</svg>
"""
    svg_path.write_text(svg, encoding="utf-8")
    png_path = ASSETS_DIR / "bpmn_horizontal.png"
    subprocess.run(
        ["rsvg-convert", "-w", "3200", "-h", "1280", "-b", "#FFFFFF", str(svg_path), "-o", str(png_path)],
        check=True,
    )
    return png_path


def capture_dashboard_screenshots(port: int = 18123) -> list[Path]:
    """Запускает локальный main.py, снимает все 7 скриншотов в 2x Retina и останавливает сервер."""
    from playwright.sync_api import sync_playwright

    server_proc = subprocess.Popen(
        [sys.executable, str(BASE_DIR / "main.py"), "--port", str(port)],
        cwd=str(BASE_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    url = f"http://127.0.0.1:{port}"
    for _ in range(40):
        try:
            urllib.request.urlopen(f"{url}/api/state", timeout=1)
            break
        except Exception:
            time.sleep(0.15)
    else:
        server_proc.terminate()
        raise RuntimeError("Сервер main.py не поднялся на порту " + str(port))

    saved: list[Path] = []
    try:
        req = urllib.request.Request(f"{url}/api/reset", data=b"{}", method="POST")
        urllib.request.urlopen(req, timeout=3)

        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path="/usr/bin/chromium",
                headless=True,
                args=["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
            )
            context = browser.new_context(
                viewport={"width": 1440, "height": 900},
                device_scale_factor=2,
            )
            page = context.new_page()
            page.route("https://fonts.googleapis.com/**", lambda route: route.abort())
            page.route("https://fonts.gstatic.com/**", lambda route: route.abort())

            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(200)

            # 1. Режим AS-IS (Без оркестратора) -> 01 Штатный расчёт (падение обоих сервисов)
            page.click("#btnAsIs")
            page.click('#scenarioList button[data-scenario="STANDARD"]')
            page.wait_for_selector("#kpiStatus .b-FAILED")
            page.wait_for_timeout(150)
            p_asis = ASSETS_DIR / "02_asis_failed.png"
            page.screenshot(path=str(p_asis), clip={"x": 0, "y": 0, "width": 1440, "height": 760})
            saved.append(p_asis)

            # 2. Переключаемся в TO-BE -> 01 Штатный расчёт (общий вид для Титульного слайда)
            page.click("#btnToBe")
            page.click('#scenarioList button[data-scenario="STANDARD"]')
            page.wait_for_selector("#kpiStatus .b-SUCCESS")
            page.wait_for_timeout(150)
            p_overview = ASSETS_DIR / "01_tobe_overview.png"
            page.screenshot(path=str(p_overview), full_page=False)
            saved.append(p_overview)

            # 3. Вкладка DQ с раскрытой строкой Expandable Row (Слайд 7)
            page.click("#tabBtnDq")
            page.wait_for_selector("table.dq-table tbody tr.clickable-row")
            page.evaluate("document.getElementById('detailsSection').scrollIntoView({block: 'start'})")
            page.wait_for_timeout(100)
            page.locator("table.dq-table tbody tr.clickable-row").first.click()
            page.wait_for_selector("tr.dq-expand-tr")
            page.wait_for_timeout(120)
            dq_box = page.locator("#detailsSection").bounding_box()
            p_dq = ASSETS_DIR / "03_dq_expanded.png"
            page.screenshot(
                path=str(p_dq),
                clip={
                    "x": max(0, dq_box["x"] - 2),
                    "y": max(0, dq_box["y"] - 2),
                    "width": dq_box["width"] + 4,
                    "height": min(470, dq_box["height"] + 4),
                },
            )
            saved.append(p_dq)

            # 4. Waterfall-трассировка с наведённым тултипом на параллельную ветку LIMITS (Слайд 8)
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(100)
            lim_row = page.locator(".wf-row.is-child").nth(1)
            rbox = lim_row.bounding_box()
            page.mouse.move(rbox["x"] + rbox["width"] * 0.52, rbox["y"] + rbox["height"] * 0.5)
            page.wait_for_selector("#wfTooltip.visible")
            page.wait_for_timeout(120)
            main_box = page.locator("main.main-col").bounding_box()
            wf_panel = page.locator("#waterfallBox").bounding_box()
            p_wf = ASSETS_DIR / "04_waterfall_tooltip.png"
            page.screenshot(
                path=str(p_wf),
                clip={
                    "x": main_box["x"],
                    "y": main_box["y"],
                    "width": main_box["width"],
                    "height": (wf_panel["y"] + wf_panel["height"]) - main_box["y"] + 8,
                },
            )
            page.mouse.move(10, 10)
            saved.append(p_wf)

            # 5. Витрина МС-1 «Лимиты по книгам» + открытый Drawer справа (Слайд 9 — фокус на таблице и Drawer без левого сайдбара)
            page.click("#tabBtnLimits")
            page.wait_for_selector("#tabContent table tbody tr.clickable-row")
            page.evaluate("document.getElementById('detailsSection').scrollIntoView({block: 'start'})")
            page.wait_for_timeout(120)
            page.locator("#tabContent table tbody tr.clickable-row").first.click()
            page.wait_for_selector("#drawer.open")
            page.wait_for_timeout(260)
            p_limits = ASSETS_DIR / "05_limits_drawer.png"
            page.screenshot(
                path=str(p_limits),
                clip={"x": 318, "y": 0, "width": 1122, "height": 760},
            )
            saved.append(p_limits)

            page.keyboard.press("Escape")
            page.wait_for_timeout(240)

            # 6. Витрина МС-2 «Форма ЦБ 0409634» (Слайд 10)
            page.click("#tabBtnPp")
            page.wait_for_selector("#tabContent table tbody tr.clickable-row")
            page.evaluate("document.getElementById('detailsSection').scrollIntoView({block: 'start'})")
            page.wait_for_timeout(140)
            pp_box = page.locator("#detailsSection").bounding_box()
            p_pp = ASSETS_DIR / "06_pp_0409634_mart.png"
            page.screenshot(
                path=str(p_pp),
                clip={
                    "x": max(0, pp_box["x"] - 2),
                    "y": max(0, pp_box["y"] - 2),
                    "width": pp_box["width"] + 4,
                    "height": min(475, pp_box["height"] + 4),
                },
            )
            saved.append(p_pp)

            # 7. Сценарий 05 «Сбой внутри расчёта РР»: временно увеличиваем высоту viewport до 1040,
            # чтобы в один кадр вошли кнопка Retry + розовая строка Waterfall + прибитый наверх CRITICAL в DQ
            page.set_viewport_size({"width": 1440, "height": 1040})
            page.evaluate("window.scrollTo(0, 0)")
            page.click('#scenarioList button[data-scenario="SERVICE_ERROR"]')
            page.wait_for_selector("#kpiStatus .b-FAILED")
            page.keyboard.press("Escape")
            page.wait_for_timeout(220)
            main_box2 = page.locator("main.main-col").bounding_box()
            p_err = ASSETS_DIR / "07_service_error_retry.png"
            page.screenshot(
                path=str(p_err),
                clip={
                    "x": main_box2["x"],
                    "y": main_box2["y"],
                    "width": main_box2["width"],
                    "height": 955,
                },
            )
            saved.append(p_err)

            browser.close()
    finally:
        server_proc.terminate()
        try:
            server_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            server_proc.kill()

    return saved


def main() -> None:
    bpmn_png = build_bpmn_svg()
    shots = capture_dashboard_screenshots()
    all_files = [bpmn_png, *shots]
    print("=== GENERATED ASSETS ===")
    for f in all_files:
        with Image.open(f) as im:
            w, h = im.size
        kb = f.stat().st_size / 1024
        print(f"  {f.name:28s} | {w:4d} x {h:4d} px | {kb:7.1f} KB")


if __name__ == "__main__":
    main()
