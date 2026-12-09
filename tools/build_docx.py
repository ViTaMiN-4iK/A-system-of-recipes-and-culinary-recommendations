"""Сборка пояснительной записки в формате DOCX по требованиям ГОСТ 7.32.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Скрипт собирает документ из частей, лежащих в docs/parts, подставляет
титульный лист, лист задания, протоколы работы системы и листинги
программного кода, после чего применяет оформление по ГОСТ 7.32-2017:

    шрифт            Times New Roman, 14 пт
    междустрочный    полуторный интервал
    абзацный отступ  1,25 см, выравнивание по ширине
    поля             левое 30, правое 15, верхнее 20, нижнее 20 мм
    нумерация        внизу страницы по центру, титульный лист не нумеруется
    рисунки          по центру, подпись под рисунком по центру
    таблицы          подпись над таблицей слева, шрифт в таблице 12 пт
    листинги         Courier New 10 пт, одинарный интервал

Запуск:  python tools/build_docx.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Mm, Pt, RGBColor

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PARTS_DIR = PROJECT_ROOT / "docs" / "parts"
IMAGES_DIR = PROJECT_ROOT / "docs" / "img"
LISTINGS_DIR = PROJECT_ROOT / "docs" / "listings"
OUTPUT_PATH = PROJECT_ROOT / "docs" / "Пояснительная_записка.docx"

PART_ORDER = [
    "01_front.md",
    "02_section1.md",
    "03_section2.md",
    "04_section3a.md",
    "05_section3b.md",
    "06_tail.md",
]

# Файлы исходного кода, включаемые в приложение В.
SOURCE_LISTINGS = [
    ("kb/rules_core.pl", "Ядро обратного вывода и жестких ограничений"),
    ("kb/forward.pl", "Продукционные правила и машина прямого вывода"),
    ("kb/frames.pl", "Фреймовая модель с наследованием и демонами"),
    ("kb/explain.pl", "Метаинтерпретатор и модуль объяснений"),
    ("src/prolog_bridge.py", "Мост между Python и Prolog"),
]

SCENARIO_TITLES = {
    1: "Базовая работа системы",
    2: "Диетическое ограничение (веганская диета)",
    3: "Аллергия как жесткое ограничение",
    4: "Жесткий лимит времени",
    5: "Ограничения по инвентарю и навыку",
    6: "Замена отсутствующих продуктов",
    7: "Учет сезонности продуктов",
    8: "Масштабирование рецепта",
    9: "Прямой (продукционный) вывод",
    10: "Пищевая совместимость в составе меню",
}

FONT_MAIN = "Times New Roman"
FONT_MONO = "Consolas"


# =====================================================================
# Служебные операции с OOXML
# =====================================================================


def set_run_font(run, name: str, size: Pt) -> None:
    """Задать шрифт прогону текста.

    Одного обращения к run.font.name недостаточно: Word хранит имя
    шрифта в нескольких атрибутах, и без явной установки ascii, hAnsi
    и cs кириллица может отобразиться другим шрифтом.
    """
    run.font.name = name
    run.font.size = size
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attribute), name)


def add_field(paragraph, instruction: str) -> None:
    """Вставить поле Word (номер страницы, оглавление)."""
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    placeholder = OxmlElement("w:t")
    placeholder.text = "Обновите поле: Ctrl+A, затем F9"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for element in (begin, instr, separate, placeholder, end):
        run._element.append(element)


def enable_update_fields(document: Document) -> None:
    """Попросить Word обновить все поля при открытии документа.

    Без этого оглавление остается пустым до ручного обновления,
    и читатель видит вместо него служебную подсказку.
    """
    settings = document.settings.element
    update = settings.find(qn("w:updateFields"))
    if update is None:
        update = OxmlElement("w:updateFields")
        settings.append(update)
    update.set(qn("w:val"), "true")


def set_cell_borders(table) -> None:
    """Включить все границы таблицы."""
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "6")
        element.set(qn("w:color"), "000000")
        borders.append(element)
    tbl_pr.append(borders)


# =====================================================================
# Настройка стилей документа
# =====================================================================


def configure_styles(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = FONT_MAIN
    normal.font.size = Pt(14)
    rpr = normal.element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attribute), FONT_MAIN)

    paragraph_format = normal.paragraph_format
    paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    paragraph_format.first_line_indent = Cm(1.25)
    paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph_format.space_after = Pt(0)
    paragraph_format.space_before = Pt(0)

    # Заголовки используют встроенные стили: без этого поле оглавления
    # не найдет ни одной записи.
    for level, size in ((1, 14), (2, 14), (3, 14)):
        style = document.styles[f"Heading {level}"]
        style.font.name = FONT_MAIN
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.italic = False
        style.font.color.rgb = RGBColor(0, 0, 0)
        heading_rpr = style.element.get_or_add_rPr()
        heading_fonts = heading_rpr.find(qn("w:rFonts"))
        if heading_fonts is None:
            heading_fonts = OxmlElement("w:rFonts")
            heading_rpr.append(heading_fonts)
        for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            heading_fonts.set(qn(attribute), FONT_MAIN)
        style.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        style.paragraph_format.space_before = Pt(12)
        style.paragraph_format.space_after = Pt(6)
        style.paragraph_format.keep_with_next = True
        style.paragraph_format.first_line_indent = Cm(1.25)
        style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT


def configure_section(section, numbered: bool, start_at: int | None = None) -> None:
    section.page_width = Mm(210)
    section.page_height = Mm(297)
    section.left_margin = Mm(30)
    section.right_margin = Mm(15)
    section.top_margin = Mm(20)
    section.bottom_margin = Mm(20)

    footer = section.footer
    footer.is_linked_to_previous = False
    paragraph = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    paragraph.text = ""
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.first_line_indent = Cm(0)
    if numbered:
        add_field(paragraph, " PAGE ")
        for run in paragraph.runs:
            set_run_font(run, FONT_MAIN, Pt(14))

    if start_at is not None:
        sect_pr = section._sectPr
        pg_num = sect_pr.find(qn("w:pgNumType"))
        if pg_num is None:
            pg_num = OxmlElement("w:pgNumType")
            sect_pr.append(pg_num)
        pg_num.set(qn("w:start"), str(start_at))


# =====================================================================
# Построители элементов документа
# =====================================================================


class Builder:
    def __init__(self) -> None:
        self.document = Document()
        configure_styles(self.document)
        configure_section(self.document.sections[0], numbered=False)
        self.figure_count = 0
        self.table_count = 0
        # Отложенный разрыв страницы. Вставлять отдельный абзац
        # с разрывом нельзя: если предыдущая страница заполнена
        # полностью, такой абзац сам уезжает на новую страницу
        # и оставляет ее пустой. Поэтому разрыв запоминается
        # и выставляется свойством следующего абзаца.
        self._pending_break = False

    # ------------------------------------------------------------------
    def _apply_pending_break(self, paragraph) -> None:
        if self._pending_break:
            paragraph.paragraph_format.page_break_before = True
            self._pending_break = False

    def plain(
        self,
        text: str = "",
        *,
        align=WD_ALIGN_PARAGRAPH.JUSTIFY,
        indent: float = 1.25,
        bold: bool = False,
        size: int = 14,
        spacing=WD_LINE_SPACING.ONE_POINT_FIVE,
        space_after: int = 0,
    ):
        paragraph = self.document.add_paragraph()
        self._apply_pending_break(paragraph)
        paragraph.alignment = align
        paragraph.paragraph_format.first_line_indent = Cm(indent)
        paragraph.paragraph_format.line_spacing_rule = spacing
        paragraph.paragraph_format.space_after = Pt(space_after)
        if text:
            self._add_formatted_runs(paragraph, text, bold=bold, size=size)
        return paragraph

    def _add_formatted_runs(self, paragraph, text: str, *, bold: bool, size: int) -> None:
        """Разобрать выделение **полужирным** и добавить прогоны текста."""
        for index, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
            if not chunk:
                continue
            run = paragraph.add_run(chunk)
            run.bold = bold or (index % 2 == 1)
            set_run_font(run, FONT_MAIN, Pt(size))

    # ------------------------------------------------------------------
    def heading(self, text: str, level: int) -> None:
        paragraph = self.document.add_paragraph(style=f"Heading {level}")
        self._apply_pending_break(paragraph)
        structural = not re.match(r"^\d", text)
        if structural and level == 1:
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.page_break_before = False
        run = paragraph.add_run(text)
        run.bold = True
        set_run_font(run, FONT_MAIN, Pt(14))

    def page_break(self) -> None:
        self._pending_break = True

    # ------------------------------------------------------------------
    def code_block(self, lines: list[str], size: int = 10) -> None:
        for line in lines:
            paragraph = self.document.add_paragraph()
            self._apply_pending_break(paragraph)
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.left_indent = Cm(0.5)
            paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.space_before = Pt(0)
            run = paragraph.add_run(line if line.strip() else " ")
            set_run_font(run, FONT_MONO, Pt(size))

    # ------------------------------------------------------------------
    def figure(self, caption: str, relative_path: str) -> None:
        path = (PROJECT_ROOT / "docs" / relative_path).resolve()
        if not path.is_file():
            print(f"  ВНИМАНИЕ: не найден рисунок {relative_path}")
            return

        from PIL import Image

        with Image.open(path) as image:
            width_px, height_px = image.size
        # Доступная ширина полосы набора: 210 - 30 - 15 = 165 мм.
        # Рисунки намеренно уменьшены относительно полосы: при ширине
        # 16 см схемы занимали почти целую страницу каждая, и объем
        # третьего раздела вдвое превышал рекомендованный методическими
        # указаниями.
        max_width_cm = 13.5
        max_height_cm = 11.5
        width_cm = max_width_cm
        height_cm = width_cm * height_px / width_px
        if height_cm > max_height_cm:
            height_cm = max_height_cm
            width_cm = height_cm * width_px / height_px

        paragraph = self.document.add_paragraph()
        self._apply_pending_break(paragraph)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.space_before = Pt(10)
        paragraph.paragraph_format.keep_with_next = True
        paragraph.add_run().add_picture(str(path), width=Cm(width_cm))

        caption_paragraph = self.document.add_paragraph()
        caption_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        caption_paragraph.paragraph_format.first_line_indent = Cm(0)
        caption_paragraph.paragraph_format.space_after = Pt(10)
        caption_paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
        run = caption_paragraph.add_run(caption)
        set_run_font(run, FONT_MAIN, Pt(12))
        self.figure_count += 1

    # ------------------------------------------------------------------
    def table(self, caption: str | None, rows: list[list[str]]) -> None:
        if caption:
            paragraph = self.document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.space_before = Pt(10)
            paragraph.paragraph_format.space_after = Pt(4)
            paragraph.paragraph_format.keep_with_next = True
            paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
            run = paragraph.add_run(caption)
            set_run_font(run, FONT_MAIN, Pt(14))

        columns = max(len(row) for row in rows)
        table = self.document.add_table(rows=0, cols=columns)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = True
        set_cell_borders(table)

        # Размер шрифта подбирается по числу колонок: широкие таблицы
        # при 12 пт не умещаются в полосу набора.
        size = 12 if columns <= 5 else (10 if columns <= 7 else 9)

        for row_index, row in enumerate(rows):
            cells = table.add_row().cells
            for column_index in range(columns):
                text = row[column_index] if column_index < len(row) else ""
                cell = cells[column_index]
                cell.text = ""
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.first_line_indent = Cm(0)
                paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.alignment = (
                    WD_ALIGN_PARAGRAPH.CENTER if row_index == 0 else WD_ALIGN_PARAGRAPH.LEFT
                )
                for index, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
                    if not chunk:
                        continue
                    run = paragraph.add_run(chunk)
                    run.bold = (row_index == 0) or (index % 2 == 1)
                    set_run_font(run, FONT_MAIN, Pt(size))
        self.table_count += 1
        self.plain("", space_after=6)

    # ------------------------------------------------------------------
    def bullet(self, text: str, numbered: bool = False) -> None:
        paragraph = self.document.add_paragraph()
        self._apply_pending_break(paragraph)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.first_line_indent = Cm(0)
        paragraph.paragraph_format.left_indent = Cm(1.25)
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
        paragraph.paragraph_format.space_after = Pt(0)
        self._add_formatted_runs(paragraph, text, bold=False, size=14)


# =====================================================================
# Титульный лист и лист задания
# =====================================================================


def build_title_page(builder: Builder) -> None:
    def centered(text: str, size: int = 14, bold: bool = False, space: int = 0) -> None:
        builder.plain(
            text,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            indent=0,
            bold=bold,
            size=size,
            spacing=WD_LINE_SPACING.SINGLE,
            space_after=space,
        )

    centered("МИНОБРНАУКИ РОССИИ", 14, True, 12)
    centered("ФЕДЕРАЛЬНОЕ ГОСУДАРСТВЕННОЕ БЮДЖЕТНОЕ ОБРАЗОВАТЕЛЬНОЕ", 12)
    centered("УЧРЕЖДЕНИЕ ВЫСШЕГО ОБРАЗОВАНИЯ", 12)
    centered('"ТУЛЬСКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ"', 12, True, 18)
    centered("Институт прикладной математики и компьютерных наук", 14, False, 60)

    centered("Система рецептов и кулинарных рекомендаций", 14, True)
    centered("(тема курсовой работы)", 11, False, 48)

    centered("ПОЯСНИТЕЛЬНАЯ ЗАПИСКА", 16, True, 6)
    centered("к курсовой работе", 14, False, 6)
    centered('по дисциплине "ЯЗЫКИ ИНЖЕНЕРИИ ЗНАНИЙ"', 14, True, 60)

    # Подписи оформляются таблицей без границ: иначе колонки
    # не выравниваются по вертикали.
    for role, position in (
        ("Студент гр. ___________", "(индекс группы)"),
        ("Руководитель __________", "(должность и ученая степень)"),
    ):
        table = builder.document.add_table(rows=2, cols=3)
        table.autofit = False
        # Ширины колонок заданы явно: при автоподборе длинная подпись
        # "(должность и ученая степень)" переносит первую колонку
        # на вторую строку и ломает выравнивание подписей.
        for row in table.rows:
            row.cells[0].width = Cm(6.0)
            row.cells[1].width = Cm(5.0)
            row.cells[2].width = Cm(5.0)
        values = [
            (role, "______________________", "______________________"),
            (position, "(подпись и дата)", "(инициалы и фамилия)"),
        ]
        for row_index, row_values in enumerate(values):
            for column_index, text in enumerate(row_values):
                cell = table.rows[row_index].cells[column_index]
                cell.text = ""
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.first_line_indent = Cm(0)
                paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                paragraph.paragraph_format.space_after = Pt(0)
                paragraph.alignment = (
                    WD_ALIGN_PARAGRAPH.LEFT if column_index == 0 else WD_ALIGN_PARAGRAPH.CENTER
                )
                run = paragraph.add_run(text)
                set_run_font(run, FONT_MAIN, Pt(11 if row_index == 1 else 13))
        builder.plain("", spacing=WD_LINE_SPACING.SINGLE, space_after=18)

    builder.plain("", spacing=WD_LINE_SPACING.SINGLE, space_after=36)
    centered("ТУЛА 20___", 14, False)


def build_task_page(builder: Builder) -> None:
    builder.page_break()

    def line(text: str, bold: bool = False, align=WD_ALIGN_PARAGRAPH.LEFT, space: int = 6) -> None:
        builder.plain(
            text,
            align=align,
            indent=0,
            bold=bold,
            spacing=WD_LINE_SPACING.ONE_POINT_FIVE,
            space_after=space,
        )

    line("ЗАДАНИЕ", True, WD_ALIGN_PARAGRAPH.CENTER, 6)
    line('на курсовую работу по дисциплине "Языки инженерии знаний"', False,
         WD_ALIGN_PARAGRAPH.CENTER, 18)

    line("студента гр. ______________________________________________________")
    line("ТЕМА: Система рецептов и кулинарных рекомендаций (вариант 30)", True)
    line("____________________________________________________________________")
    line("")
    line("Исходные данные: интеллектуальный кулинарный помощник, предлагающий "
         "рецепты на основе имеющихся продуктов, диетических ограничений, "
         "кухонного инвентаря и уровня кулинарных навыков.")
    line("")
    line("Ключевые понятия: рецепт (название, ингредиенты, шаги, время); "
         "продукт (название, категория, срок хранения); категория (овощи, "
         "мясо, рыба, специи); диета (веганская, безглютеновая, кето); "
         "инвентарь (духовка, блендер, сковорода); время приготовления "
         "(быстро, средне, долго).")
    line("")
    line("Сложные аспекты, подлежащие проработке: замена продуктов; учет "
         "сезонности; баланс вкусов; масштабирование рецептов; пищевая "
         "совместимость.")
    line("")
    line("Источники знаний: кулинарные книги; базы рецептов; диетологические "
         "таблицы; таблицы совместимости продуктов.")
    line("")
    line("Перечень подлежащих разработке вопросов: анализ предметной области "
         "и систем-аналогов; обоснование выбора моделей представления знаний; "
         "проектирование архитектуры и базы знаний; реализация базы знаний на "
         "Prolog; реализация механизмов прямого и обратного вывода и модуля "
         "объяснений; интеграция с Python; построение онтологии; обучение "
         "модели машинного обучения и реализация гибридного вывода; "
         "тестирование и оценка эффективности.")
    line("")
    line("Задание получил: __________________________________________________")
    line("Дата выдачи задания: ______________________________________________")
    line("Задание выдал: ____________________________________________________")
    line("Срок защиты курсовой работы: ______________________________________")
    line("")
    line("Замечания консультанта: ___________________________________________")
    line("____________________________________________________________________")
    line("____________________________________________________________________")
    line("")
    line("К защите допущен. Консультант работы ______________________________")
    line('"____" ___________________ 20____ г.')


# =====================================================================
# Разбор Markdown
# =====================================================================


def read_parts() -> list[str]:
    lines: list[str] = []
    for name in PART_ORDER:
        path = PARTS_DIR / name
        if not path.is_file():
            print(f"  ВНИМАНИЕ: не найдена часть {name}")
            continue
        lines.extend(path.read_text(encoding="utf-8").splitlines())
        lines.append("")
    return lines


def render(builder: Builder, lines: list[str]) -> None:
    index = 0
    total = len(lines)
    numbered_started = False

    while index < total:
        line = lines[index]
        stripped = line.strip()

        # --- Служебные маркеры ---
        if stripped == "<<TITLE_PAGE>>":
            build_title_page(builder)
            index += 1
            continue
        if stripped == "<<TASK_PAGE>>":
            build_task_page(builder)
            index += 1
            continue
        if stripped == "<<PAGEBREAK>>":
            if not numbered_started:
                # Первый разрыв после листа задания открывает новый
                # раздел документа с нумерацией страниц: титульный лист
                # и лист задания по ГОСТ не нумеруются.
                section = builder.document.add_section(WD_SECTION.NEW_PAGE)
                configure_section(section, numbered=True, start_at=3)
                numbered_started = True
            else:
                builder.page_break()
            index += 1
            continue
        if stripped == "<<TOC>>":
            builder.plain(
                "СОДЕРЖАНИЕ",
                align=WD_ALIGN_PARAGRAPH.CENTER,
                indent=0,
                bold=True,
                space_after=12,
            )
            paragraph = builder.document.add_paragraph()
            paragraph.paragraph_format.first_line_indent = Cm(0)
            # Оглавление ограничено двумя уровнями: при трех уровнях
            # оно занимало семь страниц, что несоразмерно документу.
            add_field(paragraph, r' TOC \o "1-2" \h \z \u ')
            index += 1
            continue
        if stripped == "<<LISTINGS>>":
            render_listings(builder)
            index += 1
            continue
        if stripped == "<<SCREENSHOTS>>":
            render_screenshots(builder)
            index += 1
            continue
        if stripped == "<<SOURCES>>":
            render_sources(builder)
            index += 1
            continue

        # --- Заголовки ---
        heading = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if heading:
            builder.heading(heading.group(2).strip(), len(heading.group(1)))
            index += 1
            continue

        # --- Рисунок ---
        image = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if image:
            builder.figure(image.group(1), image.group(2))
            index += 1
            continue

        # --- Блок кода ---
        if stripped.startswith("```"):
            index += 1
            block: list[str] = []
            while index < total and not lines[index].strip().startswith("```"):
                block.append(lines[index])
                index += 1
            index += 1
            builder.code_block(block)
            builder.plain("", space_after=6)
            continue

        # --- Подпись таблицы, за которой следует таблица ---
        if re.match(r"^Таблица\s+[\d.]+\s*-", stripped):
            caption = stripped
            cursor = index + 1
            while cursor < total and not lines[cursor].strip():
                cursor += 1
            if cursor < total and lines[cursor].strip().startswith("|"):
                rows, cursor = parse_table(lines, cursor)
                builder.table(caption, rows)
                index = cursor
                continue
            builder.plain(caption)
            index += 1
            continue

        # --- Таблица без подписи ---
        if stripped.startswith("|"):
            rows, index = parse_table(lines, index)
            builder.table(None, rows)
            continue

        # --- Списки ---
        if re.match(r"^[-*]\s+", stripped):
            builder.bullet("- " + re.sub(r"^[-*]\s+", "", stripped))
            index += 1
            continue
        if re.match(r"^\d+\.\s+", stripped):
            builder.bullet(stripped)
            index += 1
            continue

        # --- Обычный абзац ---
        if stripped:
            builder.plain(stripped)
        index += 1


def parse_table(lines: list[str], index: int) -> tuple[list[list[str]], int]:
    rows: list[list[str]] = []
    while index < len(lines) and lines[index].strip().startswith("|"):
        raw = lines[index].strip().strip("|")
        cells = [cell.strip() for cell in raw.split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells if cell):
            rows.append(cells)
        index += 1
    return rows, index


# =====================================================================
# Приложения
# =====================================================================


def render_listings(builder: Builder) -> None:
    """Протоколы тестовых сценариев и работы в среде SWI-Prolog."""
    for number in sorted(SCENARIO_TITLES):
        path = LISTINGS_DIR / f"scenario_{number:02d}.txt"
        if not path.is_file():
            continue
        builder.heading(f"Б.{number} Сценарий {number}. {SCENARIO_TITLES[number]}", 2)
        builder.code_block(path.read_text(encoding="utf-8").splitlines(), size=9)
        builder.plain("", space_after=6)

    demo = LISTINGS_DIR / "prolog_demo.txt"
    if demo.is_file():
        builder.heading("Б.11 Протокол работы в среде SWI-Prolog", 2)
        builder.code_block(demo.read_text(encoding="utf-8").splitlines(), size=9)


SCREENSHOTS = [
    ("gui_survey.png", "Разбор всех блюд базы знаний с указанием причин отказа"),
    ("gui_recipe.png", "Карточка блюда с составом, шагами и оценкой"),
    ("gui_inference_proof.png", "Дерево обратного логического вывода"),
    ("gui_inference_forward.png", "Результаты прямого вывода с трассой и перечнем продукций"),
    ("gui_about.png", "Сводка о составе системы и замеры времени выполнения запросов"),
]


def render_screenshots(builder: Builder) -> None:
    """Снимки экрана графического интерфейса.

    Рисунки приложения нумеруются отдельно от рисунков основного
    текста, как того требует ГОСТ 7.32.
    """
    for position, (name, title) in enumerate(SCREENSHOTS, 1):
        builder.figure(f"Рисунок Б.{position} - {title}", f"img/{name}")


def render_sources(builder: Builder) -> None:
    """Листинги ключевых файлов исходного кода."""
    for position, (relative, title) in enumerate(SOURCE_LISTINGS, 1):
        path = PROJECT_ROOT / relative
        if not path.is_file():
            print(f"  ВНИМАНИЕ: не найден файл {relative}")
            continue
        builder.heading(f"В.{position} {relative} - {title}", 2)
        builder.code_block(path.read_text(encoding="utf-8").splitlines(), size=9)
        builder.plain("", space_after=6)


# =====================================================================
# Точка входа
# =====================================================================


def finalize_in_word(path: Path) -> int | None:
    """Собрать оглавление и пересчитать страницы средствами Word.

    Поле оглавления, вставленное в документ, само по себе пусто:
    его заполняет текстовый процессор. Директива updateFields просит
    Word сделать это при открытии, но тогда читатель видит запрос
    на обновление. Если Word установлен, оглавление собирается здесь,
    и документ открывается уже готовым.

    Отсутствие Word не является ошибкой: документ остается
    работоспособным, оглавление соберется при первом открытии.
    """
    try:
        import win32com.client  # type: ignore import-not-found
    except Exception:
        print("  Word недоступен: оглавление соберется при первом открытии документа")
        return None

    word = None
    try:
        word = win32com.client.Dispatch("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        document = word.Documents.Open(str(path), False, False)
        document.Fields.Update()
        for toc in document.TablesOfContents:
            toc.Update()
        document.Repaginate()
        pages = int(document.ComputeStatistics(2))
        document.Save()
        document.Close(0)
        return pages
    except Exception as error:  # pragma: no cover - зависит от окружения
        print(f"  Word не смог обработать документ: {error}")
        return None
    finally:
        if word is not None:
            try:
                word.Quit()
            except Exception:
                pass


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print("Сборка пояснительной записки...")

    builder = Builder()
    lines = read_parts()
    render(builder, lines)
    enable_update_fields(builder.document)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    builder.document.save(str(OUTPUT_PATH))

    print(f"  рисунков вставлено: {builder.figure_count}")
    print(f"  таблиц вставлено:   {builder.table_count}")

    pages = finalize_in_word(OUTPUT_PATH)
    if pages is not None:
        print(f"  оглавление собрано, страниц в документе: {pages}")
    print(f"  документ сохранен:  {OUTPUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
