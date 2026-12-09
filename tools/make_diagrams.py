"""Построение схем архитектуры для пояснительной записки.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Схемы строятся программно, а не рисуются в графическом редакторе:
так они пересобираются одной командой после любой правки состава
системы и не расходятся с кодом.

Запуск:  python tools/make_diagrams.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.family"] = ["DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False

import matplotlib.patches as patches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = PROJECT_ROOT / "docs" / "img"

COLORS = {
    "ui": "#dbe5f1",
    "app": "#e6f0d9",
    "bridge": "#fde9d9",
    "kb": "#f2dcdb",
    "data": "#e4dfec",
    "ext": "#f5f5f5",
}
EDGE = "#5a5a5a"


def box(
    axes,
    x: float,
    y: float,
    width: float,
    height: float,
    text: str,
    color: str,
    fontsize: int = 9,
    bold: bool = False,
) -> tuple[float, float]:
    """Нарисовать прямоугольник с текстом, вернуть его центр."""
    rectangle = patches.FancyBboxPatch(
        (x, y),
        width,
        height,
        boxstyle="round,pad=0.012,rounding_size=0.02",
        linewidth=1.1,
        edgecolor=EDGE,
        facecolor=color,
    )
    axes.add_patch(rectangle)
    axes.text(
        x + width / 2,
        y + height / 2,
        text,
        ha="center",
        va="center",
        fontsize=fontsize,
        fontweight="bold" if bold else "normal",
        linespacing=1.4,
    )
    return x + width / 2, y + height / 2


def arrow(axes, start: tuple[float, float], end: tuple[float, float], text: str = "",
          style: str = "-|>", color: str = EDGE, dashed: bool = False) -> None:
    axes.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops=dict(
            arrowstyle=style,
            color=color,
            linewidth=1.2,
            linestyle="--" if dashed else "-",
            shrinkA=2,
            shrinkB=2,
        ),
    )
    if text:
        axes.text(
            (start[0] + end[0]) / 2,
            (start[1] + end[1]) / 2 + 0.012,
            text,
            ha="center",
            va="bottom",
            fontsize=7.5,
            color="#333333",
            bbox=dict(boxstyle="round,pad=0.2", facecolor="white", edgecolor="none", alpha=0.85),
        )


def new_canvas(width: float, height: float, title: str):
    figure, axes = plt.subplots(figsize=(width, height))
    axes.set_xlim(0, 1)
    axes.set_ylim(0, 1)
    axes.axis("off")
    axes.set_title(title, fontsize=13, pad=14)
    return figure, axes


def save(figure, name: str) -> Path:
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    path = IMAGES_DIR / f"{name}.png"
    figure.tight_layout()
    figure.savefig(path, dpi=160)
    plt.close(figure)
    print(f"Схема сохранена: {path}")
    return path


# =====================================================================
# Схема 1. Общая архитектура системы
# =====================================================================


def diagram_architecture() -> Path:
    figure, axes = new_canvas(12.5, 8.6, "Архитектура системы рецептов и кулинарных рекомендаций")

    # Слой представления
    axes.text(0.02, 0.955, "Слой представления", fontsize=10, fontweight="bold", color="#333333")
    gui = box(axes, 0.05, 0.855, 0.26, 0.085, "Графический интерфейс\nsrc/gui.py (tkinter)", COLORS["ui"])
    cli = box(axes, 0.37, 0.855, 0.26, 0.085, "Консольный интерфейс\nsrc/cli.py", COLORS["ui"])
    console_pl = box(
        axes, 0.69, 0.855, 0.26, 0.085,
        "Консоль SWI-Prolog\nmenu/0, demo/0, help/0", COLORS["ui"]
    )

    # Прикладной слой
    axes.text(0.02, 0.805, "Прикладной слой", fontsize=10, fontweight="bold", color="#333333")
    hybrid = box(
        axes, 0.05, 0.665, 0.27, 0.115,
        "Гибридный вывод\nsrc/hybrid.py\nфильтр правил + ранжирование", COLORS["app"]
    )
    ml = box(
        axes, 0.365, 0.665, 0.26, 0.115,
        "Модель предпочтений\nsrc/ml_model.py\nscikit-learn", COLORS["app"]
    )
    extra = box(
        axes, 0.66, 0.665, 0.27, 0.115,
        "Семантическая сеть и онтология\nsrc/semantic_net.py\nsrc/ontology.py", COLORS["app"]
    )

    # Слой интеграции
    axes.text(0.02, 0.615, "Слой интеграции", fontsize=10, fontweight="bold", color="#333333")
    bridge = box(
        axes, 0.19, 0.505, 0.62, 0.09,
        "Мост Python и Prolog: src/prolog_bridge.py (PySWIP)\n"
        "чтение - JSON-конверт api/2, запись - цели установки профиля",
        COLORS["bridge"], bold=True
    )

    # База знаний
    axes.text(0.02, 0.455, "Логическое ядро: база знаний на Prolog", fontsize=10,
              fontweight="bold", color="#333333")
    api = box(axes, 0.33, 0.355, 0.34, 0.075, "kb/json_api.pl\nсериализация результатов вывода",
              COLORS["kb"])

    facts = box(
        axes, 0.035, 0.175, 0.21, 0.145,
        "ФАКТЫ\nfacts_products.pl\nfacts_recipes.pl\nfacts_diets.pl",
        COLORS["kb"]
    )
    rules = box(
        axes, 0.265, 0.175, 0.21, 0.145,
        "ПРАВИЛА\nrules_core.pl\nrules_advanced.pl\nобратный вывод",
        COLORS["kb"]
    )
    forward = box(
        axes, 0.495, 0.175, 0.21, 0.145,
        "ПРОДУКЦИИ\nforward.pl\nпрямой вывод\nдо неподвижной точки",
        COLORS["kb"]
    )
    frames_explain = box(
        axes, 0.725, 0.175, 0.24, 0.145,
        "ФРЕЙМЫ И ОБЪЯСНЕНИЯ\nframes.pl\nexplain.pl\nметаинтерпретатор",
        COLORS["kb"]
    )

    memory = box(
        axes, 0.265, 0.045, 0.44, 0.08,
        "РАБОЧАЯ ПАМЯТЬ: user_profile.pl\nкладовая, инвентарь, диеты, аллергены, навык (assert/retract)",
        COLORS["data"]
    )

    # Связи
    arrow(axes, (gui[0], 0.855), (hybrid[0] - 0.05, 0.78))
    arrow(axes, (cli[0], 0.855), (hybrid[0] + 0.08, 0.78))
    axes.annotate(
        "",
        xy=(0.945, 0.325),
        xytext=(console_pl[0] + 0.1, 0.855),
        arrowprops=dict(arrowstyle="-|>", color=EDGE, linewidth=1.2, linestyle="--"),
    )
    axes.text(0.955, 0.60, "напрямую, без Python", fontsize=7.5, color="#333333",
              ha="center", rotation=90)
    arrow(axes, (hybrid[0], 0.665), (0.35, 0.595))
    arrow(axes, (ml[0], 0.665), (0.5, 0.595))
    arrow(axes, (extra[0], 0.665), (0.70, 0.595))
    arrow(axes, (ml[0] - 0.13, 0.72), (hybrid[0] + 0.135, 0.72), style="<|-|>",
          text="вероятность оценки")
    arrow(axes, (0.5, 0.505), (0.5, 0.43), style="<|-|>", text="JSON")
    arrow(axes, (0.42, 0.355), (0.2, 0.32))
    arrow(axes, (0.47, 0.355), (0.37, 0.32))
    arrow(axes, (0.55, 0.355), (0.6, 0.32))
    arrow(axes, (0.6, 0.355), (0.82, 0.32))
    arrow(axes, (0.37, 0.175), (0.4, 0.125), style="<|-|>")
    arrow(axes, (0.6, 0.175), (0.57, 0.125), style="<|-|>")
    arrow(axes, (0.14, 0.175), (0.3, 0.09), dashed=True)

    return save(figure, "arch_overview")


# =====================================================================
# Схема 2. Механизмы вывода
# =====================================================================


def diagram_inference() -> Path:
    figure, axes = new_canvas(12.5, 7.4, "Механизмы вывода, реализованные в системе")

    # Обратный вывод
    axes.text(0.015, 0.95, "1. Обратный вывод (от цели к фактам)", fontsize=10.5,
              fontweight="bold")
    goal = box(axes, 0.02, 0.80, 0.17, 0.085, "Цель\ncan_cook(Блюдо)", COLORS["app"], bold=True)
    hard = box(axes, 0.235, 0.80, 0.21, 0.085,
               "Жесткие ограничения\nfeasible/1", COLORS["kb"])
    ingredients = box(axes, 0.49, 0.80, 0.22, 0.085,
                      "Наличие продуктов\nи подбор замен", COLORS["kb"])
    answer = box(axes, 0.755, 0.80, 0.22, 0.085, "Ответ с объяснением\nexplain/2", COLORS["ui"])
    arrow(axes, (0.19, 0.843), (0.235, 0.843))
    arrow(axes, (0.445, 0.843), (0.49, 0.843))
    arrow(axes, (0.71, 0.843), (0.755, 0.843))

    axes.text(0.02, 0.755,
              "Аллергены -> диеты -> время -> навык -> инвентарь -> ингредиенты; "
              "первое нарушенное условие прекращает вывод",
              fontsize=8, color="#444444")

    # Прямой вывод
    axes.text(0.015, 0.69, "2. Прямой вывод (от фактов к заключениям)", fontsize=10.5,
              fontweight="bold")
    wm = box(axes, 0.02, 0.50, 0.19, 0.13,
             "Рабочая память\nсостояние кладовой\nи профиля", COLORS["data"])
    productions = box(axes, 0.255, 0.50, 0.21, 0.13,
                      "12 продукций\nЕСЛИ условия\nТО заключение", COLORS["kb"])
    apply_rules = box(axes, 0.51, 0.50, 0.21, 0.13,
                      "Применение всех\nсработавших правил\nза одну итерацию", COLORS["kb"])
    conclusions = box(axes, 0.765, 0.50, 0.21, 0.13,
                      "Заключения\nс трассой вывода\nwm_origin/2", COLORS["ui"])
    arrow(axes, (0.21, 0.565), (0.255, 0.565))
    arrow(axes, (0.465, 0.565), (0.51, 0.565))
    arrow(axes, (0.72, 0.565), (0.765, 0.565))
    axes.annotate(
        "",
        xy=(0.33, 0.50),
        xytext=(0.63, 0.47),
        arrowprops=dict(arrowstyle="-|>", color="#c0504d", linewidth=1.3,
                        connectionstyle="arc3,rad=0.35"),
    )
    axes.text(0.46, 0.435, "пока появляются новые факты (неподвижная точка)",
              fontsize=8, color="#c0504d", ha="center")

    # Гибридный вывод
    axes.text(0.015, 0.375, "3. Гибридный вывод (правила и статистическая модель)",
              fontsize=10.5, fontweight="bold")
    all_recipes = box(axes, 0.02, 0.195, 0.16, 0.13, "Все рецепты\nбазы знаний", COLORS["data"])
    filter_box = box(axes, 0.215, 0.195, 0.2, 0.13,
                     "ФИЛЬТР\nтолько правила\nжесткие ограничения", COLORS["kb"], bold=True)
    score_box = box(axes, 0.45, 0.195, 0.2, 0.13,
                    "Логическая оценка\nобеспеченность, вкус,\nсезон, время, навык", COLORS["kb"])
    model_box = box(axes, 0.45, 0.035, 0.2, 0.115,
                    "Оценка модели\nвероятность\nположительной оценки", COLORS["app"])
    mix = box(axes, 0.69, 0.14, 0.13, 0.13,
              "Смешивание\nalpha", COLORS["bridge"], bold=True)
    result = box(axes, 0.855, 0.14, 0.13, 0.13, "Рейтинг\nрекомендаций", COLORS["ui"])

    arrow(axes, (0.18, 0.26), (0.215, 0.26))
    arrow(axes, (0.415, 0.26), (0.45, 0.26))
    arrow(axes, (0.65, 0.26), (0.69, 0.225))
    arrow(axes, (0.65, 0.092), (0.69, 0.17))
    arrow(axes, (0.82, 0.205), (0.855, 0.205))
    arrow(axes, (0.26, 0.195), (0.21, 0.125), dashed=True, color="#c0504d")
    axes.text(0.105, 0.10, "отсеянные блюда дальше не оцениваются",
              fontsize=7.5, color="#c0504d", ha="left")

    axes.text(
        0.5, -0.01,
        "Жесткие ограничения проверяются ДО расчета оценок: оценка модели не способна "
        "вернуть в выдачу отсеянное блюдо",
        fontsize=8.5, color="#333333", ha="center", style="italic",
    )

    return save(figure, "inference_mechanisms")


# =====================================================================
# Схема 3. Структура базы знаний
# =====================================================================


def diagram_knowledge_base() -> Path:
    figure, axes = new_canvas(12.5, 7.8, "Структура базы знаний: предикаты и связи между ними")

    axes.text(0.015, 0.955, "Декларативные знания (факты)", fontsize=10.5, fontweight="bold")
    category = box(axes, 0.02, 0.80, 0.22, 0.115,
                   "category/3\nИд, Наименование,\nРодительская категория", COLORS["kb"])
    product = box(axes, 0.28, 0.80, 0.24, 0.115,
                  "product/6\nИд, Наименование, Категория,\nСрок, Ккал, Сезоны", COLORS["kb"])
    recipe = box(axes, 0.56, 0.80, 0.24, 0.115,
                 "recipe/7\nИд, Наименование, Кухня, Время,\nСложность, Порции, Класс", COLORS["kb"])
    equipment = box(axes, 0.84, 0.80, 0.14, 0.115, "equipment/3\nИнвентарь", COLORS["kb"])

    ingredient = box(axes, 0.28, 0.635, 0.24, 0.1,
                     "ingredient/5\nРецепт, Продукт,\nКоличество, Единица, Роль", COLORS["kb"])
    step = box(axes, 0.56, 0.635, 0.24, 0.1,
               "step/4\nРецепт, Номер,\nОписание, Инвентарь", COLORS["kb"])
    flavor = box(axes, 0.02, 0.635, 0.22, 0.1,
                 "flavor/3\nПродукт, Вкус,\nИнтенсивность", COLORS["kb"])

    substitute = box(axes, 0.02, 0.475, 0.22, 0.105,
                     "substitute/5\nИсходный, Заменитель,\nКоэффициент, Контекст, Качество",
                     COLORS["kb"], fontsize=8)
    incompatible = box(axes, 0.28, 0.475, 0.22, 0.105,
                       "incompatible/3\nПродукт A, Продукт B,\nПричина", COLORS["kb"])
    diet = box(axes, 0.54, 0.475, 0.22, 0.105,
               "diet/3 и запреты\ndiet_forbids_category/2\ndiet_forbids_product/2", COLORS["kb"])
    allergen = box(axes, 0.80, 0.475, 0.18, 0.105,
                   "allergen/2\nallergen_product/2", COLORS["kb"])

    axes.text(0.015, 0.425, "Выводимые знания (правила)", fontsize=10.5, fontweight="bold")
    subcategory = box(axes, 0.02, 0.285, 0.22, 0.105,
                      "is_subcategory/2\nрекурсивный обход\nиерархии категорий",
                      COLORS["app"], bold=True)
    forbidden = box(axes, 0.28, 0.285, 0.22, 0.105,
                    "forbidden_for_diet/2\nзапрет с приоритетом\nисключения", COLORS["app"])
    substitution = box(axes, 0.54, 0.285, 0.22, 0.105,
                       "substitution_for/5\nзамена, не нарушающая\nограничений", COLORS["app"])
    feasible = box(axes, 0.80, 0.285, 0.18, 0.105,
                   "feasible/1\nжесткие\nограничения", COLORS["app"], bold=True)

    can_cook = box(axes, 0.08, 0.135, 0.2, 0.09, "can_cook/1\nчто можно приготовить",
                   COLORS["ui"], bold=True)
    score = box(axes, 0.33, 0.135, 0.22, 0.09, "recipe_score/3\nинтегральная оценка",
                COLORS["ui"], bold=True)
    scale_box = box(axes, 0.60, 0.135, 0.18, 0.09, "scale_recipe/3\nмасштабирование", COLORS["ui"])
    explain_box = box(axes, 0.80, 0.135, 0.18, 0.09, "explain/2\nобъяснение", COLORS["ui"])

    user = box(axes, 0.28, 0.02, 0.44, 0.075,
               "Рабочая память: has_product/2, has_equipment/1, user_diet/1, "
               "user_allergen/1, user_skill/1",
               COLORS["data"], fontsize=8)

    arrow(axes, (0.4, 0.80), (0.4, 0.735), text="состоит из")
    arrow(axes, (0.68, 0.80), (0.68, 0.735))
    arrow(axes, (0.4, 0.86), (0.28, 0.86), text="категория")
    arrow(axes, (0.86, 0.80), (0.74, 0.70), text="нужен для")
    arrow(axes, (0.13, 0.80), (0.13, 0.86), style="<|-", text="")
    axes.annotate("", xy=(0.03, 0.90), xytext=(0.03, 0.845),
                  arrowprops=dict(arrowstyle="-|>", color=EDGE, linewidth=1.2,
                                  connectionstyle="arc3,rad=-1.4"))
    axes.text(0.055, 0.935, "рекурсия", fontsize=7.5, color="#333333")

    arrow(axes, (0.13, 0.80), (0.13, 0.39), dashed=True)
    arrow(axes, (0.39, 0.475), (0.39, 0.39), dashed=True)
    arrow(axes, (0.65, 0.475), (0.39, 0.39), dashed=True)
    arrow(axes, (0.13, 0.285), (0.33, 0.285), style="-|>")
    arrow(axes, (0.5, 0.285), (0.54, 0.285))
    arrow(axes, (0.76, 0.285), (0.80, 0.285))
    arrow(axes, (0.86, 0.285), (0.3, 0.19), dashed=True)
    arrow(axes, (0.18, 0.135), (0.44, 0.095), dashed=True, style="<|-")
    arrow(axes, (0.44, 0.225), (0.44, 0.19), style="<|-")

    return save(figure, "kb_structure")


# =====================================================================
# Схема 4. Представления знаний и их соответствие
# =====================================================================


def diagram_models() -> Path:
    figure, axes = new_canvas(12.0, 6.6,
                              "Модели представления знаний в системе и их источник")

    source = box(axes, 0.32, 0.80, 0.36, 0.13,
                 "ЕДИНЫЙ ИСТОЧНИК ЗНАНИЙ\nфакты базы знаний на Prolog\n"
                 "category/3, product/6, recipe/7, ingredient/5, diet/3",
                 COLORS["kb"], bold=True)

    logic = box(axes, 0.02, 0.48, 0.21, 0.18,
                "ЛОГИЧЕСКИЕ ПРАВИЛА\nrules_core.pl\nrules_advanced.pl\n\n"
                "обратный вывод,\nрекурсия, отрицание\nпо неудаче", COLORS["app"], fontsize=8.5)
    production = box(axes, 0.26, 0.48, 0.21, 0.18,
                     "ПРОДУКЦИИ\nforward.pl\n\nпрямой вывод,\nрабочая память,\n"
                     "неподвижная точка", COLORS["app"], fontsize=8.5)
    frame = box(axes, 0.50, 0.48, 0.22, 0.18,
                "ФРЕЙМЫ\nframes.pl\n\nнаследование слотов,\nзначения по умолчанию,\n"
                "присоединенные процедуры", COLORS["app"], fontsize=8.5)
    net = box(axes, 0.75, 0.48, 0.23, 0.18,
              "СЕМАНТИЧЕСКАЯ СЕТЬ\nи ОНТОЛОГИЯ OWL\n\n142 узла, 426 дуг;\n"
              "DL-ризонер HermiT", COLORS["app"], fontsize=8.5)

    for center in (logic, production, frame, net):
        arrow(axes, (0.5, 0.80), (center[0], 0.66))

    axes.text(0.5, 0.425,
              "Ни одна модель не хранит знания отдельно: все они читают одни и те же факты, "
              "поэтому рассогласование между ними невозможно",
              fontsize=9, ha="center", style="italic", color="#333333")

    question = box(axes, 0.02, 0.21, 0.21, 0.145,
                   "Отвечает на вопрос\n\"что следует\nиз фактов\"", COLORS["ui"], fontsize=8.5)
    question2 = box(axes, 0.26, 0.21, 0.21, 0.145,
                    "Отвечает на вопрос\n\"что вытекает\nиз состояния\"", COLORS["ui"],
                    fontsize=8.5)
    question3 = box(axes, 0.50, 0.21, 0.22, 0.145,
                    "Отвечает на вопрос\n\"что известно\nоб объекте\"", COLORS["ui"], fontsize=8.5)
    question4 = box(axes, 0.75, 0.21, 0.23, 0.145,
                    "Отвечает на вопрос\n\"как понятия\nсвязаны между собой\"", COLORS["ui"],
                    fontsize=8.5)

    for upper, lower in ((logic, question), (production, question2),
                         (frame, question3), (net, question4)):
        arrow(axes, (upper[0], 0.48), (lower[0], 0.355))

    axes.text(
        0.5, 0.10,
        "Проверка согласованности: классификация блюд по диетам, полученная DL-ризонером HermiT\n"
        "из аксиом онтологии, совпала с выводом правил Prolog по всем пяти диетам",
        fontsize=9, ha="center", color="#1f5c2e",
        bbox=dict(boxstyle="round,pad=0.5", facecolor="#e8f4e8", edgecolor="#9bbb59"),
    )

    return save(figure, "knowledge_models")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    diagram_architecture()
    diagram_inference()
    diagram_knowledge_base()
    diagram_models()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
