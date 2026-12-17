#!/usr/bin/env python3
"""
Генератор презентации presentation.pptx (12 слайдов, 16:9) строго по ГОСТ 7.32-2017
и дизайн-системе docs/STYLE_GUIDE.md («Анти-ИИ» инженерный стиль).
"""

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
OUTPUT_PPTX = BASE_DIR / "presentation.pptx"

# ================= РАЗМЕРЫ И ПОЛЯ (STYLE_GUIDE.md §1) =================
SLIDE_W = 13.333
SLIDE_H = 7.500
MARGIN_L = 0.700
MARGIN_R = 0.700
MARGIN_T = 0.550
MARGIN_B = 0.500
CONTENT_W = SLIDE_W - MARGIN_L - MARGIN_R  # 11.933"

# ================= ЦВЕТОВАЯ ПАЛИТРА (STYLE_GUIDE.md §2) =================
C_BG = RGBColor(0xFF, 0xFF, 0xFF)          # #FFFFFF строго белый фон
C_TEXT = RGBColor(0x1A, 0x1A, 0x1A)        # #1A1A1A основной графит
C_MUTED = RGBColor(0x59, 0x59, 0x59)       # #595959 вторичный текст / ГОСТ подписи
C_ACCENT = RGBColor(0x1B, 0x43, 0x32)      # #1B4332 глубокий зелёный акцент
C_SURFACE = RGBColor(0xF5, 0xF6, 0xF4)     # #F5F6F4 светлая подложка таблиц/кода
C_BORDER = RGBColor(0xD9, 0xDD, 0xD7)      # #D9DDD7 тонкая рамка 1 px
C_SHARED_BG = RGBColor(0xEC, 0xFD, 0xF5)   # мягкое выделение общей таблицы
C_WARN_BG = RGBColor(0xFF, 0xFB, 0xEB)     # мягкая подложка статуса WARNING
C_ERR_BG = RGBColor(0xFE, 0xF2, 0xF2)      # мягкая подложка статуса CRITICAL/FAILED

# Семантические цвета (строго для статусов данных и метрик)
C_OK = RGBColor(0x1B, 0x6B, 0x46)          # #1B6B46 SUCCESS / OK
C_WARN = RGBColor(0xB4, 0x53, 0x09)        # #B45309 WARNING
C_ERR = RGBColor(0xB9, 0x1C, 0x1C)         # #B91C1C FAILED / LIMIT_BREACH / CRITICAL

# ================= ТИПОГРАФИКА (STYLE_GUIDE.md §3) =================
FONT_SANS = "Liberation Sans"
FONT_MONO = "DejaVu Sans Mono"


def set_slide_white_bg(slide) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = C_BG


def disable_shadow(shape) -> None:
    """Полностью отключает встроенные темы теней OOXML в PowerPoint и LibreOffice."""
    shape.shadow.inherit = False
    sp = shape._element
    style = sp.find(qn("p:style"))
    if style is not None:
        eff_ref = style.find(qn("a:effectRef"))
        if eff_ref is not None:
            eff_ref.set("idx", "0")
    spPr = sp.find(qn("p:spPr"))
    if spPr is not None:
        old_eff = spPr.find(qn("a:effectLst"))
        if old_eff is not None:
            spPr.remove(old_eff)
        spPr.append(OxmlElement("a:effectLst"))


def add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    fill_color: RGBColor | None = None,
    border_color: RGBColor | None = None,
    border_pt: float = 0.75,
):
    shp = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(left),
        Inches(top),
        Inches(width),
        Inches(height),
    )
    disable_shadow(shp)
    if fill_color is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill_color

    if border_color is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
    return shp


def add_rich_runs(
    paragraph,
    segments: list[tuple[str, str]],
    base_size: float = 15.0,
    base_color: RGBColor = C_TEXT,
    line_spacing: float = 1.25,
    space_after_pt: float = 0.0,
    align=PP_ALIGN.LEFT,
) -> None:
    """
    Добавляет в параграф фрагменты с точным форматированием.
    Флаги стиля:
      'b'     - полужирный
      'm'     - моноширинный шрифт (DejaVu Sans Mono)
      'muted' - вторичный цвет #595959
      'acc'   - брендовый зелёный #1B4332
      'ok'    - #1B6B46
      'warn'  - #B45309
      'err'   - #B91C1C
      'sm'    - уменьшить размер на 1.5 pt
    """
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    paragraph.space_before = Pt(0)
    paragraph.space_after = Pt(space_after_pt)

    for text, flags_str in segments:
        flags = set(flags_str.split()) if flags_str else set()
        run = paragraph.add_run()
        run.text = text
        is_mono = "m" in flags
        run.font.name = FONT_MONO if is_mono else FONT_SANS
        sz = base_size - (1.0 if (is_mono and "full" not in flags) else 0.0)
        if "sm" in flags:
            sz -= 1.5
        run.font.size = Pt(sz)
        run.font.bold = "b" in flags

        if "muted" in flags:
            run.font.color.rgb = C_MUTED
        elif "acc" in flags:
            run.font.color.rgb = C_ACCENT
        elif "ok" in flags:
            run.font.color.rgb = C_OK
        elif "warn" in flags:
            run.font.color.rgb = C_WARN
        elif "err" in flags:
            run.font.color.rgb = C_ERR
        else:
            run.font.color.rgb = base_color


def make_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    anchor=MSO_ANCHOR.TOP,
    pad_l: float = 0.0,
    pad_r: float = 0.0,
    pad_t: float = 0.0,
    pad_b: float = 0.0,
):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(pad_l)
    tf.margin_right = Inches(pad_r)
    tf.margin_top = Inches(pad_t)
    tf.margin_bottom = Inches(pad_b)
    return tb, tf


def add_slide_header(
    slide,
    title_segments: list[tuple[str, str]] | str,
    subtitle: str | None = None,
    slide_num: int | None = None,
) -> float:
    """
    Рисует однострочный заголовок контентного слайда (22 pt Bold, без точки в конце),
    опциональный подзаголовок (14.5 pt #595959), тонкую линию-разделитель 1 px
    и сквозной номер слайда по ГОСТ в правом нижнем углу (со 2-го слайда).
    """
    set_slide_white_bg(slide)

    if isinstance(title_segments, str):
        clean_title = title_segments.rstrip(".")
        segs = [(clean_title, "b")]
    else:
        segs = list(title_segments)
        if segs:
            last_txt, last_f = segs[-1]
            segs[-1] = (last_txt.rstrip("."), last_f)

    full_txt = "".join(t for t, _ in segs)
    is_two_line = len(full_txt) > 64
    title_h = 0.78 if is_two_line else 0.42

    _, tf = make_textbox(slide, MARGIN_L, MARGIN_T - 0.04, CONTENT_W, title_h)
    add_rich_runs(tf.paragraphs[0], segs, base_size=22.0, base_color=C_TEXT, line_spacing=1.12)

    cur_y = MARGIN_T + (0.74 if is_two_line else 0.40)
    if subtitle:
        _, stf = make_textbox(slide, MARGIN_L, cur_y, CONTENT_W, 0.28)
        add_rich_runs(
            stf.paragraphs[0],
            [(subtitle.rstrip("."), "muted")],
            base_size=14.5,
            base_color=C_MUTED,
            line_spacing=1.15,
        )
        cur_y += 0.30

    # Тонкая плоская линия 1 px под шапкой слайда (без теней)
    add_rect(slide, MARGIN_L, cur_y + 0.02, CONTENT_W, 0.010, fill_color=C_BORDER, border_color=None)

    if slide_num is not None and slide_num >= 2:
        _, ntf = make_textbox(slide, SLIDE_W - MARGIN_R - 0.55, SLIDE_H - 0.42, 0.55, 0.26)
        add_rich_runs(
            ntf.paragraphs[0],
            [(str(slide_num), "muted")],
            base_size=11.5,
            base_color=C_MUTED,
            align=PP_ALIGN.RIGHT,
        )

    return cur_y + 0.16


def add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    items: list[list[tuple[str, str]]],
    base_size: float = 14.5,
    space_after_pt: float = 9.0,
    marker: str = "▪  ",
    marker_flag: str = "acc b",
) -> None:
    _, tf = make_textbox(slide, left, top, width, height)
    for idx, item_segs in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        full_segs = [(marker, marker_flag), *item_segs] if marker else item_segs
        add_rich_runs(
            p,
            full_segs,
            base_size=base_size,
            base_color=C_TEXT,
            line_spacing=1.24,
            space_after_pt=space_after_pt if idx < len(items) - 1 else 0.0,
        )


def add_figure(
    slide,
    img_path: Path,
    box_left: float,
    box_top: float,
    box_w: float,
    box_h: float,
    fig_num: int | None = None,
    caption: str | None = None,
    align_x: str = "left",
) -> tuple[float, float, float, float]:
    """
    Вставляет изображение строго пропорционально внутри (box_w, box_h),
    добавляет плоскую рамку 1 px (#D9DDD7) без теней и ГОСТ-подпись снизу:
    «Рисунок N — Название без точки».
    """
    caption_h = 0.28 if (fig_num is not None and caption) else 0.0
    avail_h = box_h - caption_h

    with Image.open(img_path) as im:
        px_w, px_h = im.size
    aspect = px_w / px_h

    if box_w / avail_h > aspect:
        pic_h = avail_h
        pic_w = pic_h * aspect
    else:
        pic_w = box_w
        pic_h = pic_w / aspect

    if align_x == "center":
        pic_left = box_left + (box_w - pic_w) / 2.0
    elif align_x == "right":
        pic_left = box_left + (box_w - pic_w)
    else:
        pic_left = box_left
    pic_top = box_top

    slide.shapes.add_picture(
        str(img_path),
        Inches(pic_left),
        Inches(pic_top),
        width=Inches(pic_w),
        height=Inches(pic_h),
    )
    # Строгая плоская рамка 1 px (#D9DDD7) поверх краёв скриншота (STYLE_GUIDE §4)
    add_rect(slide, pic_left, pic_top, pic_w, pic_h, fill_color=None, border_color=C_BORDER, border_pt=0.80)

    if fig_num is not None and caption:
        clean_cap = caption.rstrip(".")
        cap_txt = f"Рисунок {fig_num} — {clean_cap}"
        cap_w = max(pic_w, min(box_w, 5.2))
        if align_x == "center":
            cap_left = box_left + (box_w - cap_w) / 2.0
        elif align_x == "right":
            cap_left = pic_left + pic_w - cap_w
        else:
            cap_left = pic_left
        _, ctf = make_textbox(slide, cap_left, pic_top + pic_h + 0.05, cap_w, 0.24)
        add_rich_runs(
            ctf.paragraphs[0],
            [(cap_txt, "muted")],
            base_size=11.0,
            base_color=C_MUTED,
            align=PP_ALIGN.CENTER if align_x == "center" else PP_ALIGN.LEFT,
        )

    return pic_left, pic_top, pic_w, pic_h


def set_cell_border(cell, border_hex: str = "D9DDD7", width_emu: int = 9525) -> None:
    """Устанавливает тонкие границы 0.75 pt (#D9DDD7) для ячейки таблицы."""
    tcPr = cell._tc.get_or_add_tcPr()
    for edge in ("lnL", "lnR", "lnT", "lnB"):
        old = tcPr.find(qn(f"a:{edge}"))
        if old is not None:
            tcPr.remove(old)
        ln = OxmlElement(f"a:{edge}")
        ln.set("w", str(width_emu))
        ln.set("cap", "flat")
        ln.set("cmpd", "sng")
        ln.set("algn", "ctr")
        solidFill = OxmlElement("a:solidFill")
        srgbClr = OxmlElement("a:srgbClr")
        srgbClr.set("val", border_hex)
        solidFill.append(srgbClr)
        ln.append(solidFill)
        tcPr.append(ln)


def style_table_cell(
    cell,
    segments: list[tuple[str, str]],
    font_size: float = 12.0,
    bg_color: RGBColor = C_BG,
    align=PP_ALIGN.LEFT,
    pad_lr: float = 0.10,
    pad_tb: float = 0.05,
) -> None:
    cell.fill.solid()
    cell.fill.fore_color.rgb = bg_color
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(pad_lr)
    cell.margin_right = Inches(pad_lr)
    cell.margin_top = Inches(pad_tb)
    cell.margin_bottom = Inches(pad_tb)
    set_cell_border(cell)
    tf = cell.text_frame
    tf.word_wrap = True
    add_rich_runs(
        tf.paragraphs[0],
        segments,
        base_size=font_size,
        base_color=C_TEXT,
        line_spacing=1.15,
        align=align,
    )


def add_table_caption(slide, left: float, top: float, width: float, tab_num: int, title: str) -> float:
    """Подпись таблицы строго СВЕРХУ по левому краю без точки в конце (ГОСТ §4)."""
    clean = title.rstrip(".")
    _, tf = make_textbox(slide, left, top, width, 0.24)
    add_rich_runs(
        tf.paragraphs[0],
        [(f"Таблица {tab_num} — {clean}", "muted")],
        base_size=11.5,
        base_color=C_MUTED,
        align=PP_ALIGN.LEFT,
    )
    return top + 0.24


# ==============================================================================
# СБОРКА 12 СЛАЙДОВ
# ==============================================================================

def build_slide_01_title(prs: Presentation, blank_layout) -> None:
    """Слайд 1: Титульный по ГОСТ (без номера слайда, зелёный акцент слева, превью справа)."""
    slide = prs.slides.add_slide(blank_layout)
    set_slide_white_bg(slide)

    # Вертикальная линия-акцент #1B4332 слева
    add_rect(slide, MARGIN_L, 0.64, 0.060, 6.22, fill_color=C_ACCENT, border_color=None)

    tx_l = MARGIN_L + 0.26
    tx_w = 5.75

    # Надзаголовок контура
    _, ktf = make_textbox(slide, tx_l, 0.66, tx_w, 0.26)
    add_rich_runs(
        ktf.paragraphs[0],
        [("АРХИТЕКТУРА И РАЗРАБОТКА · РЫНОЧНЫЙ РИСК", "acc b")],
        base_size=11.5,
    )

    # Главный заголовок (34 pt Bold, без точки, 3 строки)
    _, htf = make_textbox(slide, tx_l, 0.98, tx_w, 1.80)
    add_rich_runs(
        htf.paragraphs[0],
        [("Оркестратор бизнес-процессов оценки рыночного риска", "b")],
        base_size=34.0,
        line_spacing=1.08,
    )

    # Подзаголовок ниже с чистым воздухом (15 pt Regular #595959)
    _, stf = make_textbox(slide, tx_l, 2.90, tx_w, 0.85)
    add_rich_runs(
        stf.paragraphs[0],
        [(
            "Централизованное управление, входной контроль Data Quality и сквозной мониторинг "
            "микросервисов «Лимиты» и «Оперативный расчёт РР (Форма ЦБ 0409634)»",
            "muted",
        )],
        base_size=14.8,
        line_spacing=1.20,
    )

    # Разделитель перед составом команды
    add_rect(slide, tx_l, 3.86, tx_w - 0.3, 0.010, fill_color=C_BORDER)

    _, rtf = make_textbox(slide, tx_l, 3.98, tx_w, 0.26)
    add_rich_runs(rtf.paragraphs[0], [("Команда проекта:", "b")], base_size=13.5)

    team = [
        [("Максим", "b"), (" — Тимлид, системный аналитик и архитектор", "")],
        [("Маша", "b"), (" — Data-инженер (Data Lineage, DQ, SQL/ETL)", "")],
        [("Владимир", "b"), (" — Backend №1 (ядро оркестратора, ", ""), ("process_id", "m"), (", API)", "")],
        [("Александр", "b"), (" — Backend №2 (микросервисы «Лимиты» и «РР 0409634»)", "")],
        [("Фёдор", "b"), (" — Frontend / UI-UX (веб-дашборд и Waterfall)", "")],
    ]
    add_bullets(
        slide,
        tx_l,
        4.28,
        tx_w,
        2.15,
        team,
        base_size=13.2,
        space_after_pt=4.5,
        marker="–  ",
        marker_flag="acc b",
    )

    # Город и год внизу по ГОСТ (без номера слайда!)
    _, ftf = make_textbox(slide, tx_l, 6.60, tx_w, 0.28)
    add_rich_runs(ftf.paragraphs[0], [("Нижний Новгород, 2026", "muted")], base_size=12.5)

    # Компактное превью дашборда справа с тонкой рамкой 1 px #D9DDD7
    add_figure(
        slide,
        ASSETS_DIR / "01_tobe_overview.png",
        box_left=6.92,
        box_top=1.35,
        box_w=5.71,
        box_h=4.75,
        fig_num=None,
        caption=None,
        align_x="right",
    )


def build_slide_02_asis_vs_tobe(prs: Presentation, blank_layout) -> None:
    """Слайд 2: Двухколоночное сравнение AS-IS vs TO-BE с разделителем."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        "Проблема изолированных сервисов и целевая модель оркестрации",
        "Переход от разрозненных контуров расчёта (AS-IS) к единому управляемому конвейеру (TO-BE)",
        slide_num=2,
    )

    col_w = (CONTENT_W - 0.56) / 2.0
    left_x = MARGIN_L
    right_x = MARGIN_L + col_w + 0.56

    # Вертикальный разделитель 1 px посередине
    add_rect(slide, MARGIN_L + col_w + 0.28, y0 + 0.05, 0.010, 5.15, fill_color=C_BORDER)

    # Шапка левой колонки AS-IS (строго 1 строка)
    add_rect(slide, left_x, y0 + 0.05, col_w, 0.44, fill_color=C_SURFACE, border_color=C_BORDER)
    add_rect(slide, left_x, y0 + 0.05, 0.055, 0.44, fill_color=C_ERR)
    _, lhtf = make_textbox(slide, left_x + 0.18, y0 + 0.12, col_w - 0.24, 0.30)
    add_rich_runs(
        lhtf.paragraphs[0],
        [("AS-IS", "m b err"), ("  —  Изолированная работа без оркестратора", "b")],
        base_size=14.5,
    )

    asis_items = [
        [
            ("Два независимых расчёта: ", "b"),
            ("контуры «Лимиты» и «Оперативный расчёт РР (0409634)» запускаются раздельно без единой точки координации.", ""),
        ],
        [
            ("Отсутствие сквозной трассировки: ", "b"),
            ("разрозненные логи не позволяют по одному ID локализовать шаг отказа («Загрузка», «Раскладка» или «Расчёт»).", ""),
        ],
        [
            ("Хрупкость на реальных выгрузках: ", "b"),
            ("опечатки в именах файлов (", ""),
            ("mortage", "m"),
            ("), смена префиксов и отсутствие некритичных кривых роняют сервисы на старте.", ""),
        ],
        [
            ("Конкуренция за общие данные и дублирование: ", "b"),
            ("оба сервиса читают общую таблицу ", ""),
            ("calypso_vtb_securities_positions", "m"),
            (", а новые проверки качества приходится дублировать в двух кодовых базах.", ""),
        ],
    ]
    add_bullets(
        slide,
        left_x + 0.04,
        y0 + 0.70,
        col_w - 0.08,
        4.55,
        asis_items,
        base_size=14.6,
        space_after_pt=13.0,
        marker="–  ",
        marker_flag="err b",
    )

    # Шапка правой колонки TO-BE (строго 1 строка)
    add_rect(slide, right_x, y0 + 0.05, col_w, 0.44, fill_color=C_SURFACE, border_color=C_BORDER)
    add_rect(slide, right_x, y0 + 0.05, 0.055, 0.44, fill_color=C_ACCENT)
    _, rhtf = make_textbox(slide, right_x + 0.18, y0 + 0.12, col_w - 0.24, 0.30)
    add_rich_runs(
        rhtf.paragraphs[0],
        [("TO-BE", "m b acc"), ("  —  Централизованный Оркестратор", "b")],
        base_size=14.5,
    )

    tobe_items = [
        [
            ("Единый сквозной идентификатор ", "b"),
            ("process_id", "m b acc"),
            (": ", "b"),
            ("UUID v4 связывает карточку запуска, шаги микросервисов, журнал DQ и обе выходные витрины.", ""),
        ],
        [
            ("Шлюзы входного контроля до расчётов: ", "b"),
            ("авторазрешение алиасов, выбор свежего среза, подстановка заглушек и проверка Data Quality блокируют мусор на входе.", ""),
        ],
        [
            ("Параллельное исполнение и SQL/ETL: ", "b"),
            ("одновременный запуск сервисов поверх ", ""),
            ("SQLite WAL", "m"),
            (", транзакционный подсчёт агрегатов и перезапуск ", ""),
            ("Retry", "m"),
            (".", ""),
        ],
        [
            ("Веб-дашборд сквозной наблюдаемости: ", "b"),
            ("шкала времени Waterfall с точностью до миллисекунд, панель инцидентов DQ и инспектор формул расчёта витрин.", ""),
        ],
    ]
    add_bullets(
        slide,
        right_x + 0.04,
        y0 + 0.70,
        col_w - 0.08,
        4.55,
        tobe_items,
        base_size=14.6,
        space_after_pt=13.0,
        marker="▪  ",
        marker_flag="acc b",
    )


def build_slide_03_data_audit(prs: Presentation, blank_layout) -> None:
    """Слайд 3: Слева 4 числовых KPI-факта аудита, справа Рисунок 1 (падение AS-IS)."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        "Профилирование данных: 17 целевых таблиц и дефекты выгрузок",
        "Результаты аудита 32 исходных файлов и демонстрация отказа сервисов в режиме AS-IS",
        slide_num=3,
    )

    left_w = 4.85
    kpis = [
        (
            "32 файла → 17 таблиц",
            C_ACCENT,
            [
                ("Выделены контуры «Лимиты» и «РР 0409634» по матрице ", ""),
                ("Книга1.xlsx", "m"),
                ("; сторонние блоки (", ""),
                ("olb_*", "m"),
                (", ", ""),
                ("ukvoodm_*", "m"),
                (") отфильтрованы.", ""),
            ],
        ),
        (
            "3 алиаса имён файлов",
            C_WARN,
            [
                ("Опечатка ", ""),
                ("mortage", "m"),
                (", смена префикса на ", ""),
                ("calypso_", "m"),
                (", цифра ", ""),
                ("2", "m"),
                (" в ", ""),
                ("allcurvesquotes2", "m"),
                (" и выбор свежего среза.", ""),
            ],
        ),
        (
            "1 эталонная заглушка",
            C_WARN,
            [
                ("Некритичный файл кривых ", ""),
                ("cmdtycurvesund", "m"),
                (" отсутствует в ", ""),
                ("data/raw/", "m"),
                (" — настроен шлюз автоподстановки.", ""),
            ],
        ),
        (
            "Дефекты качества DQ",
            C_ERR,
            [
                ("Срез ", ""),
                ("2026-04-01", "m"),
                (" при CSV за ", ""),
                ("2026-10-27", "m"),
                (", ", ""),
                ("26", "m"),
                (" и ", ""),
                ("24", "m"),
                (" дубля PK, суффикс ", ""),
                ("NEW", "m"),
                (" у ISIN, пустой ", ""),
                ("cb_rate", "m"),
                (" у ", ""),
                ("NET/GROSS", "m"),
                (".", ""),
            ],
        ),
    ]

    card_h = 1.15
    gap = 0.13
    for idx, (metric, bar_col, desc_segs) in enumerate(kpis):
        cy = y0 + 0.04 + idx * (card_h + gap)
        add_rect(slide, MARGIN_L, cy, left_w, card_h, fill_color=C_SURFACE, border_color=C_BORDER)
        add_rect(slide, MARGIN_L, cy, 0.055, card_h, fill_color=bar_col)
        _, mtf = make_textbox(slide, MARGIN_L + 0.16, cy + 0.08, left_w - 0.24, 0.28)
        flag = "m b acc" if bar_col == C_ACCENT else ("m b warn" if bar_col == C_WARN else "m b err")
        add_rich_runs(mtf.paragraphs[0], [(metric, flag)], base_size=14.8)

        _, dtf = make_textbox(slide, MARGIN_L + 0.16, cy + 0.38, left_w - 0.24, 0.72)
        add_rich_runs(dtf.paragraphs[0], desc_segs, base_size=12.6, line_spacing=1.18)

    # Справа — Рисунок 1 (падение сервисов в режиме AS-IS)
    fig_l = MARGIN_L + left_w + 0.32
    fig_w = CONTENT_W - left_w - 0.32
    add_figure(
        slide,
        ASSETS_DIR / "02_asis_failed.png",
        box_left=fig_l,
        box_top=y0 + 0.18,
        box_w=fig_w,
        box_h=4.68,
        fig_num=1,
        caption="Падение сервисов в режиме AS-IS без оркестратора",
        align_x="left",
    )


def build_slide_04_bpmn(prs: Presentation, blank_layout) -> None:
    """Слайд 4: Горизонтальная перерисованная векторная схема BPMN + 3 пояснения этапов снизу."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        [("Целевой процесс оркестрации в нотации BPMN: шаги ", "b"), ("[1–12]", "m b acc")],
        None,
        slide_num=4,
    )

    add_figure(
        slide,
        ASSETS_DIR / "bpmn_horizontal.png",
        box_left=MARGIN_L,
        box_top=y0 - 0.02,
        box_w=CONTENT_W,
        box_h=4.82,
        fig_num=2,
        caption="Целевая схема процесса оркестрации микросервисов в нотации BPMN",
        align_x="center",
    )

    # 3 коротких пояснения этапов снизу с вертикальными разделителями
    strip_y = y0 + 4.90
    col_w = (CONTENT_W - 0.40) / 3.0
    stages = [
        (
            "[1–6] Входной контроль",
            "Генерация process_id, поиск алиасов, шлюз критичности и валидация DQ до старта расчётов.",
        ),
        (
            "[7] Параллельный расчёт",
            "Одновременный запуск МС-1 «Лимиты» [L1–L6] и МС-2 «РР 0409634» [R1–R6] в двух потоках.",
        ),
        (
            "[8–12] Синхронизация и финал",
            "Сбор ответов потоков, SQL-финализация метрик, вывод витрин в UI и цепочка Retry.",
        ),
    ]
    for i, (st_head, st_body) in enumerate(stages):
        sx = MARGIN_L + i * (col_w + 0.20)
        if i > 0:
            add_rect(slide, sx - 0.10, strip_y + 0.04, 0.010, 0.78, fill_color=C_BORDER)
        _, tf = make_textbox(slide, sx, strip_y, col_w, 0.88)
        add_rich_runs(tf.paragraphs[0], [(st_head, "m b acc")], base_size=13.0, space_after_pt=3.0)
        p2 = tf.add_paragraph()
        add_rich_runs(p2, [(st_body, "")], base_size=12.5, line_spacing=1.18)


def build_slide_05_data_lineage(prs: Presentation, blank_layout) -> None:
    """Слайд 5: Таблица 1 (Data Lineage) на всю ширину с выделением общей таблицы."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        "Схема связывания данных (Data Lineage): источники и витрины",
        "Сквозная трассировка потоков данных от сырых CSV/XLSX до целевых витрин в SQLite",
        slide_num=5,
    )

    ty = add_table_caption(
        slide,
        MARGIN_L,
        y0 + 0.02,
        CONTENT_W,
        tab_num=1,
        title="Связывание данных (Data Lineage) контуров «Лимиты» и «РР 0409634»",
    )

    rows, cols = 4, 5
    tbl_shape = slide.shapes.add_table(
        rows,
        cols,
        Inches(MARGIN_L),
        Inches(ty),
        Inches(CONTENT_W),
        Inches(3.65),
    )
    tbl = tbl_shape.table
    col_widths = [1.80, 3.55, 1.30, 2.70, 2.583]
    for idx, w in enumerate(col_widths):
        tbl.columns[idx].width = Inches(w)

    headers = [
        ("Контур / Режим", PP_ALIGN.LEFT),
        ("Входные таблицы (RAW_INPUT)", PP_ALIGN.LEFT),
        ("Строк входа", PP_ALIGN.RIGHT),
        ("Промежуточный слой (STAGING)", PP_ALIGN.LEFT),
        ("Выходная витрина (MART)", PP_ALIGN.LEFT),
    ]
    for c_idx, (h_text, h_align) in enumerate(headers):
        style_table_cell(
            tbl.cell(0, c_idx),
            [(h_text, "b")],
            font_size=12.0,
            bg_color=C_SURFACE,
            align=h_align,
            pad_tb=0.05,
        )

    # Строка 1: МС-1 «Лимиты»
    r1 = [
        ([("МС-1 «Лимиты»\n", "b"), ("[L1–L6]", "m acc")], PP_ALIGN.LEFT),
        ([
            ("calypso_trade", "m"), (" (1 500), ", ""),
            ("repo_trades", "m"), (" (837), ", ""),
            ("riskmeasure", "m"), (" (1 500), ", ""),
            ("riskmeasureelement", "m"), (" (1 000), ", ""),
            ("rmdataitems", "m"), (" (1 000), ", ""),
            ("cmdtycurvesund", "m"), (" (заглушка, 5)", ""),
        ], PP_ALIGN.LEFT),
        ([("6 785", "m b")], PP_ALIGN.RIGHT),
        ([
            ("stg_calypso_trade", "m b"),
            (" (2 337 сделок по ", ""),
            ("trade_id", "m"),
            (") + ", ""),
            ("book_limits.json", "m"),
        ], PP_ALIGN.LEFT),
        ([
            ("mart_limit_breaches", "m b acc"),
            ("\n11 книг: риск (млрд ₽), лимит и % утилизации", ""),
        ], PP_ALIGN.LEFT),
    ]
    for c_idx, (segs, al) in enumerate(r1):
        style_table_cell(tbl.cell(1, c_idx), segs, font_size=11.4, bg_color=C_BG, align=al, pad_tb=0.045)

    # Строка 2: ВЫДЕЛЕННАЯ ОБЩАЯ ТАБЛИЦА ПЕРЕСЕЧЕНИЯ
    r2 = [
        ([("ОБЩАЯ ТАБЛИЦА\n", "b acc"), ("SHARED READ", "m b ok")], PP_ALIGN.LEFT),
        ([
            ("calypso_vtb_securities_positions", "m b acc"),
            ("\nКлючи: ", "muted"),
            ("position_id, book, product_code_isin, trade_currency", "m"),
        ], PP_ALIGN.LEFT),
        ([("1 948", "m b acc")], PP_ALIGN.RIGHT),
        ([
            ("Параллельное чтение из потоков МС-1 (по ", ""),
            ("book", "m"),
            (") и МС-2 (по ", ""),
            ("ISIN", "m"),
            (")", ""),
        ], PP_ALIGN.LEFT),
        ([
            ("Единый срез позиций бумаг для обоих контуров", "b acc"),
        ], PP_ALIGN.LEFT),
    ]
    for c_idx, (segs, al) in enumerate(r2):
        style_table_cell(tbl.cell(2, c_idx), segs, font_size=11.4, bg_color=C_SHARED_BG, align=al, pad_tb=0.045)

    # Строка 3: МС-2 «Оперативный расчёт РР»
    r3 = [
        ([("МС-2 «РР 0409634»\n", "b"), ("[R1–R6]", "m acc")], PP_ALIGN.LEFT),
        ([
            ("allcurvesquotes2", "m"), (", ", ""),
            ("cbonds_emissions", "m"), (" (1 000), ", ""),
            ("cbonds_stocks", "m"), (" (1 000), ", ""),
            ("check_livetrades", "m"), (", ", ""),
            ("mortage_amortization", "m"), (", ", ""),
            ("f0409634.xlsx", "m"),
        ], PP_ALIGN.LEFT),
        ([("4 631", "m b")], PP_ALIGN.RIGHT),
        ([
            ("Очистка суффикса ", ""),
            ("NEW", "m b"),
            (" у ISIN акций Cbonds и свод по ", ""),
            ("cur_name", "m"),
        ], PP_ALIGN.LEFT),
        ([
            ("mart_v_0409634_v1", "m b acc"),
            ("\n54 строки ЦБ: 43 валюты, 9 металлов, ", ""),
            ("NET/GROSS", "m"),
        ], PP_ALIGN.LEFT),
    ]
    for c_idx, (segs, al) in enumerate(r3):
        style_table_cell(tbl.cell(3, c_idx), segs, font_size=11.4, bg_color=C_BG, align=al, pad_tb=0.045)

    # Итоговая плашка строго внизу с запасом воздуха под таблицей
    add_rect(slide, MARGIN_L, 6.24, CONTENT_W, 0.44, fill_color=C_SURFACE, border_color=C_BORDER)
    add_rect(slide, MARGIN_L, 6.24, 0.055, 0.44, fill_color=C_ACCENT)
    _, ntf = make_textbox(slide, MARGIN_L + 0.18, 6.33, CONTENT_W - 0.28, 0.28)
    add_rich_runs(
        ntf.paragraphs[0],
        [
            ("Итого под контролем оркестратора: ", "b"),
            ("17", "m b acc"),
            (" уникальных таблиц в реестре ", ""),
            ("data/reference/table_registry.json", "m"),
            (" (разделитель CSV — ", ""),
            ("'$'", "m"),
            (")", ""),
        ],
        base_size=12.2,
    )


def build_slide_06_process_id_sql(prs: Presentation, blank_layout) -> None:
    """Слайд 6: Слева тезисы process_id + SQLite WAL, справа блок SQL-кода финализации."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        [("Сквозной идентификатор ", "b"), ("process_id", "m b acc"), (" и база телеметрии (", "b"), ("SQLite WAL", "m b"), (")", "b")],
        "Реляционная модель хранения статусов, таймингов и автоматический SQL/ETL-подсчёт агрегатов",
        slide_num=6,
    )

    left_w = 5.45
    items = [
        [
            ("Единый ключ трассировки: ", "b"),
            ("на шаге ", ""),
            ("[2]", "m"),
            (" генерируется ", ""),
            ("UUID v4 (process_id)", "m b acc"),
            (", связывающий через ", ""),
            ("FOREIGN KEY", "m"),
            (" все 9 таблиц схемы ", ""),
            ("db/schema.sql", "m"),
            (".", ""),
        ],
        [
            ("Полная структура журнала БД: ", "b"),
            ("таблицы ", ""),
            ("processes", "m"),
            (" (статус, время, ", ""),
            ("retry_of_process_id", "m"),
            ("), ", ""),
            ("step_logs", "m"),
            (" (длительность шагов в мс), ", ""),
            ("dq_errors", "m"),
            (", ", ""),
            ("stg_*", "m"),
            (" и ", ""),
            ("mart_*", "m"),
            (".", ""),
        ],
        [
            ("Параллельная запись без блокировок: ", "b"),
            ("режим ", ""),
            ("PRAGMA journal_mode = WAL", "m"),
            (" и потоковый мьютекс ", ""),
            ("_DB_LOCK", "m"),
            (" исключают ", ""),
            ("database is locked", "m"),
            (" при работе двух потоков.", ""),
        ],
        [
            ("Атомарная SQL-финализация (шаг ", "b"),
            ("[10]", "m b"),
            ("): ", "b"),
            ("транзакционный ", ""),
            ("UPDATE", "m"),
            (" агрегирует критические ошибки, предупреждения DQ и число пробитых лимитов.", ""),
        ],
    ]
    add_bullets(
        slide,
        MARGIN_L,
        y0 + 0.08,
        left_w,
        5.20,
        items,
        base_size=14.3,
        space_after_pt=12.0,
    )

    # Правый блок — чистый моноширинный SQL на светлой подложке #F5F6F4
    code_l = MARGIN_L + left_w + 0.35
    code_w = CONTENT_W - left_w - 0.35
    code_h = 5.38

    add_rect(slide, code_l, y0 + 0.04, code_w, code_h, fill_color=C_SURFACE, border_color=C_BORDER)
    add_rect(slide, code_l, y0 + 0.04, code_w, 0.36, fill_color=C_BG, border_color=C_BORDER)
    _, chtf = make_textbox(slide, code_l + 0.14, y0 + 0.10, code_w - 0.28, 0.26)
    add_rich_runs(
        chtf.paragraphs[0],
        [("db/status_updates.sql", "m b acc"), ("  ·  Транзакционная финализация по process_id", "muted")],
        base_size=11.8,
    )

    sql_lines = [
        [("PRAGMA", "m b acc"), (" journal_mode = ", "m"), ("WAL", "m b"), (";  ", "m"), ("PRAGMA", "m b acc"), (" foreign_keys = ", "m"), ("ON", "m b"), (";", "m")],
        [("", "m")],
        [("-- Шаг [10] BPMN: агрегация статусов и метрик по process_id", "m muted")],
        [("UPDATE", "m b acc"), (" processes", "m b")],
        [("SET", "m b acc"), (" status = :final_status,", "m")],
        [("    finished_at = :finished_at,", "m")],
        [("    duration_ms = :duration_ms,", "m")],
        [("    total_warnings = (", "m")],
        [("        ", "m"), ("SELECT COUNT", "m b acc"), ("(*) ", "m"), ("FROM", "m b acc"), (" dq_errors", "m")],
        [("        ", "m"), ("WHERE", "m b acc"), (" process_id = :process_id", "m")],
        [("          ", "m"), ("AND", "m b acc"), (" severity = ", "m"), ("'WARNING'", "m warn")],
        [("    ),", "m")],
        [("    total_errors = (", "m")],
        [("        ", "m"), ("SELECT COUNT", "m b acc"), ("(*) ", "m"), ("FROM", "m b acc"), (" dq_errors", "m")],
        [("        ", "m"), ("WHERE", "m b acc"), (" process_id = :process_id", "m")],
        [("          ", "m"), ("AND", "m b acc"), (" severity = ", "m"), ("'CRITICAL'", "m err")],
        [("    ),", "m")],
        [("    limit_breaches_count = (", "m")],
        [("        ", "m"), ("SELECT COUNT", "m b acc"), ("(*) ", "m"), ("FROM", "m b acc"), (" mart_limit_breaches", "m")],
        [("        ", "m"), ("WHERE", "m b acc"), (" process_id = :process_id", "m")],
        [("          ", "m"), ("AND", "m b acc"), (" status = ", "m"), ("'LIMIT_BREACH'", "m err")],
        [("    )", "m")],
        [("WHERE", "m b acc"), (" process_id = :process_id;", "m b")],
    ]

    _, stf = make_textbox(slide, code_l + 0.16, y0 + 0.48, code_w - 0.30, code_h - 0.54)
    for idx, line_segs in enumerate(sql_lines):
        p = stf.paragraphs[0] if idx == 0 else stf.add_paragraph()
        add_rich_runs(p, line_segs, base_size=11.0, line_spacing=1.12)


def build_slide_07_dq_engine(prs: Presentation, blank_layout) -> None:
    """Слайд 7: Сверху компактная Таблица 2 (4 правила DQ), снизу Рисунок 3 (таблица DQ с раскрытой строкой)."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        "Входной контроль и правила качества данных (Data Quality)",
        None,
        slide_num=7,
    )

    ty = add_table_caption(
        slide,
        MARGIN_L,
        y0 - 0.04,
        CONTENT_W,
        tab_num=2,
        title="Правила входного контроля файлов и валидации данных перед запуском микросервисов",
    )

    tbl_shape = slide.shapes.add_table(
        5,
        4,
        Inches(MARGIN_L),
        Inches(ty),
        Inches(CONTENT_W),
        Inches(1.48),
    )
    tbl = tbl_shape.table
    widths = [2.15, 2.25, 1.75, 5.783]
    for i, w in enumerate(widths):
        tbl.columns[i].width = Inches(w)
    for r_i in range(5):
        tbl.rows[r_i].height = Inches(0.29)

    hdrs = ["Код правила DQ", "Проверяемая сущность", "Реакция шлюза", "Инженерная логика контроля"]
    for c_idx, h in enumerate(hdrs):
        style_table_cell(tbl.cell(0, c_idx), [(h, "b")], font_size=11.0, bg_color=C_SURFACE, pad_tb=0.02)

    dq_rows = [
        (
            [("FILE_ALIAS_RESOLVED", "m b acc")],
            [("allcurvesquotes2, mortage", "m")],
            [("INFO · Автомаппинг", "b ok")],
            [("Автопоиск файлов по маскам алиасов и выбор свежего среза", "")],
        ),
        (
            [("FILE_MISSING", "m b warn")],
            [("cmdtycurvesund / CSV", "m")],
            [("WARNING / FAILED", "b warn")],
            [("Некритичный CSV → заглушка; критичный CSV → стоп на шаге [3–4]", "")],
        ),
        (
            [("CONDITIONAL_NULL", "m b acc")],
            [("v_0409634_v1 · cb_rate", "m")],
            [("INFO / FAILED", "b acc")],
            [("Курс ЦБ обязателен для валют и допустимо пуст у строк NET / GROSS", "")],
        ),
        (
            [("DATA_TYPE / STALE_DATE", "m b err")],
            [("calypso_trade, 0409634", "m")],
            [("FAILED / WARNING", "b err")],
            [("Стоп [5–6] при ошибке типа числа; фиксация дублей PK и 2026-04-01", "")],
        ),
    ]
    for r_idx, row_cells in enumerate(dq_rows, start=1):
        for c_idx, segs in enumerate(row_cells):
            style_table_cell(tbl.cell(r_idx, c_idx), segs, font_size=10.8, bg_color=C_BG, pad_tb=0.02)

    # Снизу с чистым зазором — Рисунок 3 (скриншот таблицы DQ с раскрытой строкой)
    add_figure(
        slide,
        ASSETS_DIR / "03_dq_expanded.png",
        box_left=MARGIN_L,
        box_top=3.08,
        box_w=CONTENT_W,
        box_h=3.78,
        fig_num=3,
        caption="Панель инцидентов Data Quality с фильтрами критичности и раскрытой карточкой файла",
        align_x="center",
    )


def build_slide_08_waterfall(prs: Presentation, blank_layout) -> None:
    """Слайд 8: Крупный скриншот Waterfall-трассировки (65% ширины) + 3 акцента с таймингами справа."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        "Сквозная наблюдаемость: KPI запуска и параллельный Waterfall-таймлайн",
        None,
        slide_num=8,
    )

    wf_w = 7.70
    add_figure(
        slide,
        ASSETS_DIR / "04_waterfall_tooltip.png",
        box_left=MARGIN_L,
        box_top=y0 + 0.04,
        box_w=wf_w,
        box_h=5.65,
        fig_num=4,
        caption="Трассировка параллельного выполнения микросервисов на шкале Waterfall",
        align_x="left",
    )

    rx = MARGIN_L + wf_w + 0.33
    rw = CONTENT_W - wf_w - 0.33

    # Строгая вертикальная линия слева от 3 инженерных акцентов
    add_rect(slide, rx, y0 + 0.14, 0.040, 4.75, fill_color=C_ACCENT)

    _, tf = make_textbox(slide, rx + 0.18, y0 + 0.12, rw - 0.18, 4.95)
    blocks = [
        (
            [("Мгновенная сводка по ", "b"), ("#process_id", "m b acc")],
            [
                ("Полный конвейер двух сервисов выполняется за ", ""),
                ("~250–350 мс", "m b"),
                (", входной контроль проверяет ", ""),
                ("12 754", "m b"),
                (" строки в 13 файлах.", ""),
            ],
        ),
        (
            [("Дерево параллельных спанов от шага ", "b"), ("[7]", "m b acc")],
            [
                ("Дочерние ветки ", ""),
                ("LIMITS [L1–L6]", "m"),
                (" и ", ""),
                ("РР 634 [R1–R6]", "m"),
                (" отображаются одновременно на единой шкале времени от ", ""),
                ("0 мс", "m"),
                (" до финала.", ""),
            ],
        ),
        (
            [("Интерактивная связка с логами DQ", "b")],
            [
                ("Тултип показывает точный старт ", ""),
                ("+X мс", "m"),
                (", длительность и число строк, а клик по спану фильтрует таблицу DQ по контуру.", ""),
            ],
        ),
    ]
    for idx, (head_segs, body_segs) in enumerate(blocks):
        p_head = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        add_rich_runs(p_head, head_segs, base_size=14.8, line_spacing=1.18, space_after_pt=3.0)
        p_body = tf.add_paragraph()
        add_rich_runs(
            p_body,
            body_segs,
            base_size=14.0,
            line_spacing=1.24,
            space_after_pt=16.0 if idx < len(blocks) - 1 else 0.0,
        )


def build_slide_09_limits_mart(prs: Presentation, blank_layout) -> None:
    """Слайд 9: Слева Рисунок 5 (витрина «Лимиты» + Drawer), справа структурные метрики и формула."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        [("Микросервис 1 «Лимиты»: контроль торговых книг (", "b"), ("mart_limit_breaches", "m b acc"), (")", "b")],
        None,
        slide_num=9,
    )

    fig_w = 7.35
    add_figure(
        slide,
        ASSETS_DIR / "05_limits_drawer.png",
        box_left=MARGIN_L,
        box_top=y0 + 0.04,
        box_w=fig_w,
        box_h=5.65,
        fig_num=5,
        caption="Витрина контроля лимитов торговых книг с открытым инспектором расчёта (Drawer)",
        align_x="left",
    )

    rx = MARGIN_L + fig_w + 0.30
    rw = CONTENT_W - fig_w - 0.30

    stat_boxes = [
        ("ВОРОНКА ДАННЫХ МС-1", "6 785 → 2 337 → 11 книг", "acc", "Вход CSV → stg_calypso_trade → витрина лимитов"),
        ("ПРЕВЫШЕНИЕ ЛИМИТА (> 100%)", "4 книги · макс. 143.26%", "err", "RU_Kondor_LIQ_REPKSU: 286.53 из 200.00 млрд ₽"),
        ("ПРЕДУПРЕЖДЕНИЕ (85–100%)", "1 книга · 98.70% (WARNING)", "warn", "RU_Kondor_RU_CRP_ISS: 9.87 из 10.00 млрд ₽"),
    ]
    bh = 1.22
    for idx, (lbl, val, col_flag, sub) in enumerate(stat_boxes):
        by = y0 + 0.04 + idx * (bh + 0.14)
        bg = C_ERR_BG if col_flag == "err" else (C_WARN_BG if col_flag == "warn" else C_SURFACE)
        add_rect(slide, rx, by, rw, bh, fill_color=bg, border_color=C_BORDER)
        _, tf = make_textbox(slide, rx + 0.14, by + 0.08, rw - 0.24, bh - 0.14)
        add_rich_runs(tf.paragraphs[0], [(lbl, "b muted")], base_size=10.5, space_after_pt=2.0)
        p2 = tf.add_paragraph()
        add_rich_runs(p2, [(val, f"m b {col_flag}")], base_size=15.0, space_after_pt=3.0)
        p3 = tf.add_paragraph()
        add_rich_runs(p3, [(sub, "")], base_size=12.0, line_spacing=1.15)

    fy = y0 + 0.04 + 3 * (bh + 0.14)
    add_rect(slide, rx, fy, rw, 1.18, fill_color=C_SURFACE, border_color=C_BORDER)
    _, ftf = make_textbox(slide, rx + 0.14, fy + 0.08, rw - 0.24, 1.04)
    add_rich_runs(ftf.paragraphs[0], [("Формула оценки риска книги (Drawer):", "b")], base_size=12.2, space_after_pt=4.0)
    fp = ftf.add_paragraph()
    add_rich_runs(
        fp,
        [("Риск = Меры риска (USD × 95 ₽) + Объём РЕПО + 5% × Номинал позиций", "m")],
        base_size=11.5,
        line_spacing=1.20,
    )


def build_slide_10_pp_0409634(prs: Presentation, blank_layout) -> None:
    """Слайд 10: Сверху 3 тезиса по форме ЦБ 0409634, снизу Рисунок 6 (витрина 0409634)."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        [("Микросервис 2 «Оперативный расчёт РР»: форма Банка России ", "b"), ("0409634", "m b acc")],
        None,
        slide_num=10,
    )

    col_w = (CONTENT_W - 0.40) / 3.0
    top_cards = [
        (
            "1 948 позиций + Cbonds",
            [
                ("Нормализация ISIN акций (очистка технического суффикса ", ""),
                ("NEW", "m b"),
                (") и мэппинг бумаг со справочниками ", ""),
                ("cbonds_*", "m"),
                (".", ""),
            ],
        ),
        (
            "54 строки mart_v_0409634_v1",
            [
                ("Формирование полного отчёта ОВП: ", ""),
                ("43", "m b"),
                (" иностранные валюты, ", ""),
                ("9", "m b"),
                (" драгметаллов и сводные строки ", ""),
                ("NET / GROSS", "m b"),
                (".", ""),
            ],
        ),
        (
            "Контроль нормативов ЦБ РФ",
            [
                ("Балансовая позиция ", ""),
                ("≤ 50%", "m b"),
                (" капитала (превышение у ", ""),
                ("CNY — 67.24%", "m b err"),
                (") и общая ОВП ", ""),
                ("≤ 10%", "m b"),
                (" капитала.", ""),
            ],
        ),
    ]
    for i, (head, body_segs) in enumerate(top_cards):
        cx = MARGIN_L + i * (col_w + 0.20)
        add_rect(slide, cx, y0, col_w, 1.24, fill_color=C_SURFACE, border_color=C_BORDER)
        add_rect(slide, cx, y0, col_w, 0.045, fill_color=C_ACCENT)
        _, tf = make_textbox(slide, cx + 0.14, y0 + 0.10, col_w - 0.26, 1.08)
        add_rich_runs(tf.paragraphs[0], [(head, "m b acc")], base_size=13.5, space_after_pt=4.0)
        p2 = tf.add_paragraph()
        add_rich_runs(p2, body_segs, base_size=12.4, line_spacing=1.18)

    add_figure(
        slide,
        ASSETS_DIR / "06_pp_0409634_mart.png",
        box_left=MARGIN_L,
        box_top=y0 + 1.40,
        box_w=CONTENT_W,
        box_h=4.30,
        fig_num=6,
        caption="Выходная витрина отчётной формы Банка России 0409634 с контролем лимитов ОВП",
        align_x="center",
    )


def build_slide_11_fault_isolation_retry(prs: Presentation, blank_layout) -> None:
    """Слайд 11: Слева разбор изоляции отказов и Retry, справа Рисунок 7 (розовая строка Waterfall + Retry)."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        [("Локализация отказов и повторный запуск процесса (", "b"), ("Retry", "m b acc"), (")", "b")],
        "Изоляция ошибок между параллельными ветками и сохранение аудиторского следа перезапусков",
        slide_num=11,
    )

    left_w = 4.85
    points = [
        [
            ("Ранняя блокировка на входе (", "b"),
            ("02–04", "m b"),
            ("): ", "b"),
            ("при пропаже обязательного CSV или ошибке типа поля оркестратор останавливает конвейер на шагах ", ""),
            ("[3–6]", "m"),
            (", не запуская микросервисы впустую.", ""),
        ],
        [
            ("Изоляция сбоя микросервиса (", "b"),
            ("05–06", "m b"),
            ("): ", "b"),
            ("при аварии на шаге ", ""),
            ("[R4–R5]", "m b err"),
            (" (", ""),
            ("NaN", "m"),
            (" в ", ""),
            ("NET/GROSS", "m"),
            (") параллельный контур «Лимиты» штатно сохраняет витрину, а упавший спан подсвечивается в Waterfall.", ""),
        ],
        [
            ("Прозрачный перезапуск ", "b"),
            ("Retry", "m b acc"),
            (": ", "b"),
            ("кнопка повтора создаёт новый ", ""),
            ("process_id", "m"),
            (" и связывает его с аварийным запуском через внешнее поле ", ""),
            ("retry_of_process_id", "m b"),
            (".", ""),
        ],
    ]
    add_bullets(
        slide,
        MARGIN_L,
        y0 + 0.16,
        left_w,
        4.95,
        points,
        base_size=14.4,
        space_after_pt=16.0,
    )

    fig_l = MARGIN_L + left_w + 0.30
    fig_w = CONTENT_W - left_w - 0.30
    add_figure(
        slide,
        ASSETS_DIR / "07_service_error_retry.png",
        box_left=fig_l,
        box_top=y0 + 0.04,
        box_w=fig_w,
        box_h=5.32,
        fig_num=7,
        caption="Локализация сбоя на шаге [R4–R5] в Waterfall и кнопка Retry",
        align_x="right",
    )


def build_slide_12_outcomes(prs: Presentation, blank_layout) -> None:
    """Слайд 12: Итоги (4 пронумерованных инженерных результата + масштабируемость) в чистой сетке 2×2."""
    slide = prs.slides.add_slide(blank_layout)
    y0 = add_slide_header(
        slide,
        "Инженерные итоги проекта и масштабируемость архитектуры",
        "Все требования кейса реализованы в автономном прототипе на Python и SQLite WAL",
        slide_num=12,
    )

    gap_x = 0.33
    gap_y = 0.28
    cw = (CONTENT_W - gap_x) / 2.0
    ch = 2.34

    outcomes = [
        (
            "01",
            "100% наблюдаемость по process_id",
            [
                ("Единый идентификатор ", ""),
                ("UUID v4", "m b"),
                (" связывает входные проверки, тайминги каждого шага микросервисов в ", ""),
                ("step_logs", "m"),
                (", журнал ", ""),
                ("dq_errors", "m"),
                (" и обе расчётные витрины на одном экране дашборда.", ""),
            ],
        ),
        (
            "02",
            "Защита от дефектов реальных выгрузок",
            [
                ("Декларативный входной контур автоматически разрешает ", ""),
                ("3", "m b"),
                (" алиаса имён файлов, выбирает свежий срез, подключает заглушку ", ""),
                ("cmdtycurvesund", "m"),
                (" и проверяет условный ", ""),
                ("NOT NULL", "m"),
                (" для формы ", ""),
                ("0409634", "m"),
                (".", ""),
            ],
        ),
        (
            "03",
            "Параллельный расчёт и быстрый Retry",
            [
                ("Одновременное выполнение «Лимитов» (", ""),
                ("11", "m b"),
                (" книг) и «РР 0409634» (", ""),
                ("54", "m b"),
                (" строки) занимает ", ""),
                ("~300 мс", "m b"),
                (" благодаря ", ""),
                ("ThreadPoolExecutor", "m"),
                (" и ", ""),
                ("SQLite WAL", "m"),
                (" с полной цепочкой ", ""),
                ("retry_of_process_id", "m"),
                (".", ""),
            ],
        ),
        (
            "04",
            "Масштабирование контуров без правок ядра",
            [
                ("Для включения 3-го и 4-го сервисов (например, брокерских выгрузок ", ""),
                ("olb_*", "m"),
                (" из той же папки) достаточно добавить паспорт таблиц в ", ""),
                ("table_registry.json", "m"),
                (" и функцию шага в ", ""),
                ("services.py", "m"),
                (".", ""),
            ],
        ),
    ]

    for idx, (num_str, title_str, body_segs) in enumerate(outcomes):
        r = idx // 2
        c = idx % 2
        bx = MARGIN_L + c * (cw + gap_x)
        by = y0 + 0.14 + r * (ch + gap_y)

        add_rect(slide, bx, by, cw, ch, fill_color=C_SURFACE, border_color=C_BORDER)
        add_rect(slide, bx, by, 0.055, ch, fill_color=C_ACCENT)

        # Строгий моноширинный индекс 01..04 и однострочный заголовок
        _, ntf = make_textbox(slide, bx + 0.22, by + 0.18, 0.58, 0.34)
        add_rich_runs(ntf.paragraphs[0], [(num_str, "m b acc")], base_size=17.5)

        _, htf = make_textbox(slide, bx + 0.74, by + 0.20, cw - 0.92, 0.36)
        add_rich_runs(htf.paragraphs[0], [(title_str, "b")], base_size=15.0, line_spacing=1.15)

        add_rect(slide, bx + 0.22, by + 0.64, cw - 0.44, 0.010, fill_color=C_BORDER)

        _, btf = make_textbox(slide, bx + 0.22, by + 0.78, cw - 0.44, ch - 0.90)
        add_rich_runs(btf.paragraphs[0], body_segs, base_size=13.8, line_spacing=1.26)


def main() -> None:
    required_assets = [
        "01_tobe_overview.png",
        "02_asis_failed.png",
        "03_dq_expanded.png",
        "04_waterfall_tooltip.png",
        "05_limits_drawer.png",
        "06_pp_0409634_mart.png",
        "07_service_error_retry.png",
        "bpmn_horizontal.png",
    ]
    missing = [name for name in required_assets if not (ASSETS_DIR / name).exists()]
    if missing:
        raise FileNotFoundError(f"Отсутствуют визуальные ассеты в {ASSETS_DIR}: {missing}")

    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank_layout = prs.slide_layouts[6]

    build_slide_01_title(prs, blank_layout)
    build_slide_02_asis_vs_tobe(prs, blank_layout)
    build_slide_03_data_audit(prs, blank_layout)
    build_slide_04_bpmn(prs, blank_layout)
    build_slide_05_data_lineage(prs, blank_layout)
    build_slide_06_process_id_sql(prs, blank_layout)
    build_slide_07_dq_engine(prs, blank_layout)
    build_slide_08_waterfall(prs, blank_layout)
    build_slide_09_limits_mart(prs, blank_layout)
    build_slide_10_pp_0409634(prs, blank_layout)
    build_slide_11_fault_isolation_retry(prs, blank_layout)
    build_slide_12_outcomes(prs, blank_layout)

    prs.save(str(OUTPUT_PPTX))
    kb = OUTPUT_PPTX.stat().st_size / 1024
    print(f"Собрана презентация: {OUTPUT_PPTX} ({len(prs.slides)} слайдов, {kb:.1f} KB)")


if __name__ == "__main__":
    main()
