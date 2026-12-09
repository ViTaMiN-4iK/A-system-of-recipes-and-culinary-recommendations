"""Графический интерфейс системы рецептов и кулинарных рекомендаций.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Интерфейс построен на библиотеке tkinter, входящей в стандартную
поставку Python: для учебной системы это снимает вопрос установки
дополнительных пакетов, а возможностей оконного интерфейса достаточно.

Как и консольный интерфейс, окно не содержит знаний о предметной
области. Разделение строгое: все вкладки обращаются к базе знаний
через единственный объект KnowledgeBase и показывают то, что вернул
логический вывод. Благодаря этому изменение правил в Prolog
немедленно отражается в интерфейсе без правки Python-кода.

Запуск:  python src/gui.py
"""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from hybrid import DEFAULT_ALPHA, HybridRecommender  # noqa: E402
from prolog_bridge import KnowledgeBase  # noqa: E402

SEASONS = {"spring": "весна", "summer": "лето", "autumn": "осень", "winter": "зима"}
TASTES = {
    "sweet": "сладкий",
    "sour": "кислый",
    "salty": "соленый",
    "bitter": "горький",
    "umami": "умами",
    "spicy": "острый",
}


class CheckList(ttk.Frame):
    """Прокручиваемый список с флажками.

    Штатного виджета такого рода в tkinter нет: Listbox не умеет
    флажки, а набор Checkbutton не прокручивается. Поэтому флажки
    размещаются на Canvas с полосой прокрутки.
    """

    def __init__(self, master: tk.Misc, height: int = 240, columns: int = 1) -> None:
        super().__init__(master)
        self._canvas = tk.Canvas(self, height=height, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._inner = ttk.Frame(self._canvas)
        self._inner.bind(
            "<Configure>",
            lambda _event: self._canvas.configure(scrollregion=self._canvas.bbox("all")),
        )
        self._canvas.create_window((0, 0), window=self._inner, anchor="nw")
        self._canvas.configure(yscrollcommand=scrollbar.set)
        self._canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._columns = columns
        self._variables: dict[str, tk.BooleanVar] = {}

    def fill(self, options: list[tuple[str, str]], selected: set[str]) -> None:
        for child in self._inner.winfo_children():
            child.destroy()
        self._variables.clear()
        for index, (key, title) in enumerate(options):
            variable = tk.BooleanVar(value=key in selected)
            self._variables[key] = variable
            checkbutton = ttk.Checkbutton(self._inner, text=title, variable=variable)
            checkbutton.grid(
                row=index // self._columns,
                column=index % self._columns,
                sticky="w",
                padx=4,
                pady=1,
            )

    def selection(self) -> list[str]:
        return [key for key, variable in self._variables.items() if variable.get()]

    def set_all(self, value: bool) -> None:
        for variable in self._variables.values():
            variable.set(value)


class Application(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Система рецептов и кулинарных рекомендаций. Вариант 30")
        self.geometry("1180x780")
        self.minsize(960, 640)

        self.kb: KnowledgeBase | None = None
        self.recommender: HybridRecommender | None = None
        self.catalog: dict[str, Any] = {}
        self.alpha = DEFAULT_ALPHA
        self.taste_variables: dict[str, tk.DoubleVar] = {}
        # Словари заполняются после загрузки базы знаний; пустые
        # значения по умолчанию защищают обработчики событий,
        # которые могут сработать до окончания загрузки.
        self._recommendations: dict[str, Any] = {}
        self._recipe_by_name: dict[str, str] = {}
        self._instance_by_name: dict[str, str] = {}
        self._skill_by_name: dict[str, str] = {}

        self.status = tk.StringVar(value="Загрузка базы знаний на Prolog...")
        ttk.Label(self, textvariable=self.status, anchor="w", padding=(8, 4)).pack(
            side="bottom", fill="x"
        )

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=6, pady=6)

        self._build_profile_tab()
        self._build_recommendations_tab()
        self._build_survey_tab()
        self._build_recipe_tab()
        self._build_inference_tab()
        self._build_frames_tab()
        self._build_about_tab()

        self.after(120, self._load_knowledge_base)

    # ------------------------------------------------------------------
    # Загрузка базы знаний
    # ------------------------------------------------------------------

    def _load_knowledge_base(self) -> None:
        """Загрузить базу знаний в отдельном потоке.

        Загрузка занимает заметное время, и выполнять ее в основном
        потоке нельзя: окно на это время перестает отвечать и выглядит
        зависшим. Поток только готовит объекты, а обновление виджетов
        выполняется в основном потоке через after - обращаться
        к tkinter из постороннего потока недопустимо.
        """

        def worker() -> None:
            try:
                kb = KnowledgeBase()
                catalog = kb.catalog()
                recommender = HybridRecommender(kb)
            except Exception as error:  # pragma: no cover - зависит от окружения
                self.after(0, lambda: self._loading_failed(error))
                return
            self.after(0, lambda: self._loading_done(kb, catalog, recommender))

        threading.Thread(target=worker, daemon=True).start()

    def _loading_failed(self, error: Exception) -> None:
        self.status.set("База знаний не загружена")
        messagebox.showerror(
            "Ошибка запуска",
            f"Не удалось загрузить базу знаний:\n\n{error}\n\n"
            "Проверьте, установлен ли SWI-Prolog и библиотека pyswip.",
        )

    def _loading_done(
        self,
        kb: KnowledgeBase,
        catalog: dict[str, Any],
        recommender: HybridRecommender,
    ) -> None:
        self.kb = kb
        self.catalog = catalog
        self.recommender = recommender

        statistics = kb.statistics().get("statistics", {})
        mode = (
            "гибридный вывод"
            if recommender.model_available
            else "экспертный режим, модель не обучена"
        )
        self.status.set(
            f"База знаний загружена: {statistics.get('recipes')} рецептов, "
            f"{statistics.get('products')} продуктов, "
            f"{statistics.get('productions')} продукционных правил. Режим: {mode}."
        )
        self._fill_catalog_widgets()
        self._load_profile_into_widgets()
        self.refresh_recommendations()
        self.refresh_survey()
        self._fill_about()

    # ------------------------------------------------------------------
    # Вкладка "Профиль"
    # ------------------------------------------------------------------

    def _build_profile_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Профиль")

        left = ttk.Frame(tab)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right = ttk.Frame(tab)
        right.pack(side="right", fill="y")

        ttk.Label(left, text="Что есть в кладовой", font=("", 10, "bold")).pack(anchor="w")
        self.pantry_list = CheckList(left, height=300, columns=3)
        self.pantry_list.pack(fill="both", expand=True, pady=(2, 6))

        buttons = ttk.Frame(left)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Отметить все", command=lambda: self.pantry_list.set_all(True)).pack(side="left")
        ttk.Button(buttons, text="Снять все", command=lambda: self.pantry_list.set_all(False)).pack(side="left", padx=4)

        ttk.Label(right, text="Инвентарь", font=("", 10, "bold")).pack(anchor="w")
        self.equipment_list = CheckList(right, height=150)
        self.equipment_list.pack(fill="x", pady=(2, 6))

        ttk.Label(right, text="Диеты", font=("", 10, "bold")).pack(anchor="w")
        self.diet_list = CheckList(right, height=120)
        self.diet_list.pack(fill="x", pady=(2, 6))

        ttk.Label(right, text="Аллергены", font=("", 10, "bold")).pack(anchor="w")
        self.allergen_list = CheckList(right, height=110)
        self.allergen_list.pack(fill="x", pady=(2, 6))

        form = ttk.Frame(right)
        form.pack(fill="x", pady=(4, 0))

        ttk.Label(form, text="Навык").grid(row=0, column=0, sticky="w")
        self.skill_variable = tk.StringVar(value="amateur")
        self.skill_combo = ttk.Combobox(form, textvariable=self.skill_variable, state="readonly", width=16)
        self.skill_combo.grid(row=0, column=1, sticky="w", pady=2)

        ttk.Label(form, text="Лимит времени, мин").grid(row=1, column=0, sticky="w")
        self.time_variable = tk.IntVar(value=90)
        ttk.Spinbox(form, from_=5, to=300, increment=5, textvariable=self.time_variable, width=8).grid(
            row=1, column=1, sticky="w", pady=2
        )

        ttk.Label(form, text="Порций").grid(row=2, column=0, sticky="w")
        self.portions_variable = tk.IntVar(value=4)
        ttk.Spinbox(form, from_=1, to=20, textvariable=self.portions_variable, width=8).grid(
            row=2, column=1, sticky="w", pady=2
        )

        ttk.Label(form, text="Сезон").grid(row=3, column=0, sticky="w")
        self.season_variable = tk.StringVar(value="осень")
        ttk.Combobox(
            form,
            textvariable=self.season_variable,
            values=list(SEASONS.values()),
            state="readonly",
            width=16,
        ).grid(row=3, column=1, sticky="w", pady=2)

        ttk.Label(right, text="Вкусовые предпочтения", font=("", 10, "bold")).pack(
            anchor="w", pady=(10, 0)
        )
        ttk.Label(
            right,
            text="от -1 (не люблю) до 1 (люблю);\nучитываются моделью предпочтений",
            foreground="#555555",
        ).pack(anchor="w")
        tastes = ttk.Frame(right)
        tastes.pack(fill="x", pady=(2, 6))
        for index, (taste, name) in enumerate(TASTES.items()):
            variable = tk.DoubleVar(value=0.0)
            self.taste_variables[taste] = variable
            ttk.Label(tastes, text=name, width=10).grid(row=index, column=0, sticky="w")
            ttk.Scale(tastes, from_=-1.0, to=1.0, variable=variable, length=140).grid(
                row=index, column=1, sticky="w"
            )

        ttk.Label(right, text="Доверие правилам (alpha)", font=("", 10, "bold")).pack(anchor="w")
        self.alpha_variable = tk.DoubleVar(value=DEFAULT_ALPHA)
        ttk.Scale(right, from_=0.0, to=1.0, variable=self.alpha_variable, length=200).pack(anchor="w")
        self.alpha_label = ttk.Label(right, text="")
        self.alpha_label.pack(anchor="w")
        self.alpha_variable.trace_add("write", lambda *_: self._update_alpha_label())
        self._update_alpha_label()

        actions = ttk.Frame(right)
        actions.pack(fill="x", pady=(12, 0))
        ttk.Button(actions, text="Применить профиль", command=self.apply_profile).pack(fill="x")
        ttk.Button(actions, text="Профиль по умолчанию", command=self.reset_profile).pack(
            fill="x", pady=4
        )

    def _update_alpha_label(self) -> None:
        value = self.alpha_variable.get()
        self.alpha_label.config(
            text=f"правила {value * 100:.0f} процентов / модель {(1 - value) * 100:.0f} процентов"
        )

    def _fill_catalog_widgets(self) -> None:
        products = sorted(self.catalog["products"], key=lambda row: (row["category_name"], row["name"]))
        self.pantry_list.fill([(row["id"], row["name"]) for row in products], set())
        self.equipment_list.fill(
            [(row["id"], row["name"]) for row in self.catalog["equipment"]], set()
        )
        self.diet_list.fill([(row["id"], row["name"]) for row in self.catalog["diets"]], set())
        self.allergen_list.fill(
            [(row["id"], row["name"]) for row in self.catalog["allergens"]], set()
        )
        skills = {row["name"]: row["id"] for row in self.catalog["skills"]}
        self._skill_by_name = skills
        self.skill_combo.configure(values=list(skills))

        recipes = sorted(self.catalog["recipes"], key=lambda row: row["name"])
        self._recipe_by_name = {row["name"]: row["id"] for row in recipes}
        names = list(self._recipe_by_name)
        self.recipe_combo.configure(values=names)
        self.inference_combo.configure(values=names)
        products_and_recipes = names + [row["name"] for row in products]
        self._instance_by_name = dict(self._recipe_by_name)
        self._instance_by_name.update({row["name"]: row["id"] for row in products})
        self.frame_combo.configure(values=products_and_recipes)
        if names:
            self.recipe_combo.set(names[0])
            self.inference_combo.set(names[0])
            self.frame_combo.set(names[0])

    def _load_profile_into_widgets(self) -> None:
        assert self.kb is not None
        profile = self.kb.profile()
        products = sorted(self.catalog["products"], key=lambda row: (row["category_name"], row["name"]))
        self.pantry_list.fill(
            [(row["id"], row["name"]) for row in products],
            {row["id"] for row in profile.get("products", [])},
        )
        self.equipment_list.fill(
            [(row["id"], row["name"]) for row in self.catalog["equipment"]],
            {row["id"] for row in profile.get("equipment", [])},
        )
        self.diet_list.fill(
            [(row["id"], row["name"]) for row in self.catalog["diets"]],
            {row["id"] for row in profile.get("diets", [])},
        )
        self.allergen_list.fill(
            [(row["id"], row["name"]) for row in self.catalog["allergens"]],
            {row["id"] for row in profile.get("allergens", [])},
        )
        self.skill_variable.set(profile.get("skill_name", "Любитель"))
        self.time_variable.set(int(profile.get("time_limit", 90)))
        self.portions_variable.set(int(profile.get("portions", 4)))
        self.season_variable.set(SEASONS.get(profile.get("season", "autumn"), "осень"))

    def apply_profile(self) -> None:
        if self.kb is None:
            return
        season_id = next(
            (key for key, name in SEASONS.items() if name == self.season_variable.get()),
            "autumn",
        )
        skill_id = self._skill_by_name.get(self.skill_variable.get(), "amateur")
        pantry = self.pantry_list.selection()
        if not pantry:
            messagebox.showwarning(
                "Пустая кладовая",
                "Не отмечено ни одного продукта. Рекомендации будут пустыми.",
            )
        self.kb.apply_profile(
            pantry={product: None for product in pantry},
            equipment=self.equipment_list.selection(),
            diets=self.diet_list.selection(),
            allergens=self.allergen_list.selection(),
            skill=skill_id,
            time_limit=int(self.time_variable.get()),
            portions=int(self.portions_variable.get()),
            season=season_id,
        )
        self.alpha = float(self.alpha_variable.get())
        self.status.set("Профиль применен, вывод пересчитан.")
        self.refresh_recommendations()
        self.refresh_survey()

    def reset_profile(self) -> None:
        if self.kb is None:
            return
        self.kb.load_default_profile()
        self._load_profile_into_widgets()
        self.status.set("Загружен профиль по умолчанию.")
        self.refresh_recommendations()
        self.refresh_survey()

    def _taste_weights(self) -> dict[str, float]:
        return {taste: variable.get() for taste, variable in self.taste_variables.items()}

    # ------------------------------------------------------------------
    # Вкладка "Рекомендации"
    # ------------------------------------------------------------------

    def _build_recommendations_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Рекомендации")

        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Button(top, text="Пересчитать", command=self.refresh_recommendations).pack(side="left")
        ttk.Label(top, text="   Показать блюд:").pack(side="left")
        self.limit_variable = tk.IntVar(value=5)
        ttk.Spinbox(top, from_=1, to=20, textvariable=self.limit_variable, width=5).pack(side="left")

        columns = ("score", "prolog", "model", "time", "kcal")
        self.recommendation_tree = ttk.Treeview(tab, columns=columns, show="tree headings", height=10)
        self.recommendation_tree.heading("#0", text="Блюдо")
        self.recommendation_tree.heading("score", text="Итог")
        self.recommendation_tree.heading("prolog", text="Правила")
        self.recommendation_tree.heading("model", text="Модель, баллы")
        self.recommendation_tree.heading("time", text="Время, мин")
        self.recommendation_tree.heading("kcal", text="Ккал")
        self.recommendation_tree.column("#0", width=320)
        for column in columns:
            self.recommendation_tree.column(column, width=110, anchor="center")
        self.recommendation_tree.pack(fill="both", expand=True, pady=6)
        self.recommendation_tree.bind("<<TreeviewSelect>>", self._on_recommendation_selected)

        ttk.Label(tab, text="Обоснование рекомендации", font=("", 10, "bold")).pack(anchor="w")
        self.recommendation_text = ScrolledText(tab, height=14, wrap="word")
        self.recommendation_text.pack(fill="both", expand=True)

    def refresh_recommendations(self) -> None:
        if self.recommender is None:
            return
        self.alpha = float(self.alpha_variable.get())
        items = self.recommender.recommend(
            int(self.limit_variable.get()), self._taste_weights(), alpha=self.alpha
        )
        self.recommendation_tree.delete(*self.recommendation_tree.get_children())
        self._recommendations = {item.recipe_id: item for item in items}
        for item in items:
            card = item.card
            self.recommendation_tree.insert(
                "",
                "end",
                iid=item.recipe_id,
                text=item.name,
                values=(
                    f"{item.hybrid_score:.1f}",
                    f"{item.prolog_score:.1f}",
                    f"{item.ml_rating:.1f}",
                    card["time"],
                    card["kcal"],
                ),
            )
        self.recommendation_text.delete("1.0", "end")
        if items:
            self.recommendation_tree.selection_set(items[0].recipe_id)
            self._show_recommendation(items[0].recipe_id)
        else:
            self.recommendation_text.insert(
                "end",
                "Из отмеченных продуктов без замен приготовить нечего.\n\n"
                "Откройте вкладку \"Разбор базы знаний\": там для каждого блюда\n"
                "указано, чего именно не хватает и какое ограничение нарушено.",
            )

    def _on_recommendation_selected(self, _event: Any) -> None:
        selection = self.recommendation_tree.selection()
        if selection:
            self._show_recommendation(selection[0])

    def _show_recommendation(self, recipe_id: str) -> None:
        item = self._recommendations.get(recipe_id)
        if item is None:
            return
        self.recommendation_text.delete("1.0", "end")
        self.recommendation_text.insert("end", f"{item.name}\n\n")
        for line in item.explanation:
            self.recommendation_text.insert("end", f"- {line}\n")

    # ------------------------------------------------------------------
    # Вкладка "Разбор базы знаний"
    # ------------------------------------------------------------------

    def _build_survey_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Разбор базы знаний")

        ttk.Label(
            tab,
            text="Все блюда базы знаний с указанием статуса и причины отказа",
            font=("", 10, "bold"),
        ).pack(anchor="w")
        ttk.Button(tab, text="Пересчитать", command=self.refresh_survey).pack(anchor="w", pady=4)

        columns = ("status", "score", "detail")
        self.survey_tree = ttk.Treeview(tab, columns=columns, show="tree headings")
        self.survey_tree.heading("#0", text="Блюдо")
        self.survey_tree.heading("status", text="Статус")
        self.survey_tree.heading("score", text="Оценка")
        self.survey_tree.heading("detail", text="Чего не хватает или почему отказано")
        self.survey_tree.column("#0", width=260)
        self.survey_tree.column("status", width=200)
        self.survey_tree.column("score", width=70, anchor="center")
        self.survey_tree.column("detail", width=560)
        self.survey_tree.pack(fill="both", expand=True)

        self.survey_tree.tag_configure("available", background="#e8f4e8")
        self.survey_tree.tag_configure("with_substitution", background="#f2f7e8")
        self.survey_tree.tag_configure("nearly", background="#fdf6e3")
        self.survey_tree.tag_configure("rejected", background="#f8eceb")

    def refresh_survey(self) -> None:
        if self.kb is None:
            return
        survey = self.kb.survey()
        self.survey_tree.delete(*self.survey_tree.get_children())
        order = {"available": 0, "with_substitution": 1, "nearly": 2, "rejected": 3}
        rows = sorted(
            survey.get("recipes", []),
            key=lambda row: (order.get(row["status"], 9), -row["score"]),
        )
        for row in rows:
            detail = ""
            if row["missing"]:
                detail = "купить: " + ", ".join(item["name"] for item in row["missing"])
            elif row["reason"]:
                detail = row["reason"]
            self.survey_tree.insert(
                "",
                "end",
                iid=row["id"],
                text=row["name"],
                values=(row["status_text"], f"{row['score']:.1f}", detail),
                tags=(row["status"],),
            )

    # ------------------------------------------------------------------
    # Вкладка "Рецепт"
    # ------------------------------------------------------------------

    def _build_recipe_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Рецепт")

        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Label(top, text="Блюдо:").pack(side="left")
        self.recipe_combo = ttk.Combobox(top, state="readonly", width=42)
        self.recipe_combo.pack(side="left", padx=4)
        ttk.Button(top, text="Показать", command=self.show_recipe).pack(side="left")
        ttk.Label(top, text="   Порций:").pack(side="left")
        self.scale_variable = tk.IntVar(value=4)
        ttk.Spinbox(top, from_=1, to=30, textvariable=self.scale_variable, width=5).pack(side="left")
        ttk.Button(top, text="Пересчитать и список покупок", command=self.show_scaling).pack(
            side="left", padx=4
        )

        self.recipe_text = ScrolledText(tab, wrap="word")
        self.recipe_text.pack(fill="both", expand=True, pady=6)

    def show_recipe(self) -> None:
        if self.kb is None:
            return
        recipe_id = self._recipe_by_name.get(self.recipe_combo.get())
        if not recipe_id:
            return
        response = self.kb.card(recipe_id)
        self.recipe_text.delete("1.0", "end")
        if not response.get("ok"):
            self.recipe_text.insert("end", str(response.get("error")))
            return
        recipe = response["recipe"]
        card = response["card"]

        write = self.recipe_text.insert
        write("end", f"{recipe['name']}\n")
        write("end", "=" * 70 + "\n")
        write(
            "end",
            f"Кухня: {recipe['cuisine']}   Время: {recipe['time']} мин "
            f"({recipe['time_class_name']})   Сложность: {recipe['difficulty_name']}\n",
        )
        write("end", f"Выход: {recipe['portions']} порц.   {recipe['kcal']} ккал на порцию\n")
        diets = recipe.get("suitable_diets", [])
        diet_names = {row["id"]: row["name"] for row in self.catalog["diets"]}
        write(
            "end",
            "Подходит для диет: "
            + (", ".join(diet_names.get(d, d) for d in diets) if diets else "нет")
            + "\n\n",
        )

        write("end", "ИНГРЕДИЕНТЫ\n")
        for item in recipe["ingredients"]:
            mark = {"key": "*", "spice": "+", "optional": " "}.get(item["role"], " ")
            write(
                "end",
                f"  {mark} {item['product_name']:<30}{item['qty']:>7} "
                f"{item['unit_name']:<6} ({item['role_name']})\n",
            )
        write("end", "\n  * ключевой ингредиент, + специя\n\n")

        write("end", "ПРИГОТОВЛЕНИЕ\n")
        for step in recipe["steps"]:
            write("end", f"  {step['n']}. {step['text']} ({step['equipment_name']})\n")

        write("end", "\nТРЕБУЕМЫЙ ИНВЕНТАРЬ\n  ")
        write("end", ", ".join(item["name"] for item in recipe["equipment"]) + "\n\n")

        write("end", f"ОЦЕНКА В ТЕКУЩЕМ ПРОФИЛЕ: {card['score']} из 100\n")
        for line in card["explanation"]:
            write("end", f"  - {line}\n")

    def show_scaling(self) -> None:
        if self.kb is None:
            return
        recipe_id = self._recipe_by_name.get(self.recipe_combo.get())
        if not recipe_id:
            return
        wanted = int(self.scale_variable.get())
        scaled = self.kb.scale(recipe_id, wanted)
        shopping = self.kb.shopping(recipe_id, wanted)

        self.recipe_text.delete("1.0", "end")
        write = self.recipe_text.insert
        if not scaled.get("ok"):
            write("end", str(scaled.get("error")))
            return
        write("end", f"{scaled['name']}: пересчет на {wanted} порц.\n")
        write("end", "=" * 70 + "\n")
        write(
            "end",
            f"Исходный выход: {scaled['base_portions']} порц., "
            f"коэффициент пересчета: {scaled['factor']:.2f}\n",
        )
        write(
            "end",
            "Специи пересчитаны нелинейно (коэффициент в степени 0,7): при увеличении\n"
            "объема блюда вдвое количество соли и пряностей увеличивать вдвое нельзя.\n\n",
        )
        for item in scaled["items"]:
            write(
                "end",
                f"  {item['product_name']:<30}{item['qty']:>8} "
                f"{item['unit_name']:<6} ({item['role_name']})\n",
            )
        write("end", "\nСПИСОК ПОКУПОК\n")
        for line in shopping.get("lines", []):
            write("end", f"  {line}\n")

    # ------------------------------------------------------------------
    # Вкладка "Механизмы вывода"
    # ------------------------------------------------------------------

    def _build_inference_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Механизмы вывода")

        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Label(top, text="Блюдо:").pack(side="left")
        self.inference_combo = ttk.Combobox(top, state="readonly", width=38)
        self.inference_combo.pack(side="left", padx=4)
        ttk.Button(top, text="Дерево обратного вывода", command=self.show_proof).pack(side="left")
        ttk.Button(top, text="Почему отклонено", command=self.show_rejection).pack(
            side="left", padx=4
        )
        ttk.Button(top, text="Прямой вывод", command=self.show_forward_chain).pack(side="left")

        self.inference_text = ScrolledText(tab, wrap="none", font=("Consolas", 9))
        self.inference_text.pack(fill="both", expand=True, pady=6)
        scrollbar = ttk.Scrollbar(tab, orient="horizontal", command=self.inference_text.xview)
        scrollbar.pack(fill="x")
        self.inference_text.configure(xscrollcommand=scrollbar.set)

    def show_proof(self) -> None:
        if self.kb is None:
            return
        recipe_id = self._recipe_by_name.get(self.inference_combo.get())
        if not recipe_id:
            return
        response = self.kb.proof(recipe_id)
        self.inference_text.delete("1.0", "end")
        write = self.inference_text.insert
        write("end", f"ОБРАТНЫЙ ВЫВОД: цель can_cook({recipe_id})\n")
        write("end", "=" * 78 + "\n")
        if not response.get("ok"):
            write("end", str(response.get("error")))
            return
        if response["proved"]:
            write(
                "end",
                f"Цель доказана. Глубина дерева вывода: {response['depth']}, "
                f"узлов: {response['size']}.\n\n",
            )
        else:
            write("end", "Цель не доказана при текущем профиле.\n\n")
        for line in response["lines"]:
            write("end", line + "\n")

    def show_rejection(self) -> None:
        if self.kb is None:
            return
        recipe_id = self._recipe_by_name.get(self.inference_combo.get())
        if not recipe_id:
            return
        response = self.kb.rejection(recipe_id)
        self.inference_text.delete("1.0", "end")
        write = self.inference_text.insert
        if not response.get("ok"):
            write("end", str(response.get("error")))
            return
        write("end", "ПРОВЕРКА ЖЕСТКИХ ОГРАНИЧЕНИЙ\n")
        write("end", "=" * 78 + "\n")
        for line in response["lines"]:
            write("end", line + "\n")

    def show_forward_chain(self) -> None:
        if self.kb is None:
            return
        response = self.kb.forward_chain()
        self.inference_text.delete("1.0", "end")
        write = self.inference_text.insert
        write("end", "ПРЯМОЙ (ПРОДУКЦИОННЫЙ) ВЫВОД\n")
        write("end", "=" * 78 + "\n")
        write(
            "end",
            f"Итераций до неподвижной точки: {response['cycles']}, "
            f"выведено фактов: {response['fact_count']}.\n\n",
        )
        write("end", "ЗАКЛЮЧЕНИЯ\n")
        for line in response.get("report", []) or ["  содержательных заключений не выведено"]:
            write("end", f"  - {line}\n")

        write("end", "\nТРАССА ВЫВОДА\n")
        for step in response.get("trace", []):
            write("end", f"  итерация {step['cycle']}, правило {step['rule']:<5}{step['fact']}\n")

        write("end", "\nПРОДУКЦИОННЫЕ ПРАВИЛА БАЗЫ ЗНАНИЙ\n")
        for production in response.get("productions", []):
            write("end", f"  {production['id']:<5}{production['text']}\n")

    # ------------------------------------------------------------------
    # Вкладка "Фреймы"
    # ------------------------------------------------------------------

    def _build_frames_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="Фреймы")

        top = ttk.Frame(tab)
        top.pack(fill="x")
        ttk.Label(top, text="Объект:").pack(side="left")
        self.frame_combo = ttk.Combobox(top, state="readonly", width=42)
        self.frame_combo.pack(side="left", padx=4)
        ttk.Button(top, text="Показать фрейм", command=self.show_frame).pack(side="left")

        self.frame_info = ttk.Label(tab, text="", anchor="w")
        self.frame_info.pack(fill="x", pady=4)

        columns = ("value", "origin")
        self.frame_tree = ttk.Treeview(tab, columns=columns, show="tree headings")
        self.frame_tree.heading("#0", text="Слот")
        self.frame_tree.heading("value", text="Значение")
        self.frame_tree.heading("origin", text="Источник значения")
        self.frame_tree.column("#0", width=180)
        self.frame_tree.column("value", width=560)
        self.frame_tree.column("origin", width=300)
        self.frame_tree.pack(fill="both", expand=True)

        self.frame_tree.tag_configure("override", background="#fdf0e0")
        self.frame_tree.tag_configure("inherited", background="#e8f0f8")
        self.frame_tree.tag_configure("default", background="#f2f2f2")
        self.frame_tree.tag_configure("computed", background="#e8f4e8")

        legend = (
            "Источник значения слота: переопределено на экземпляре, унаследовано "
            "от фрейма-класса, значение по умолчанию, вычислено присоединенной процедурой."
        )
        ttk.Label(tab, text=legend, foreground="#555555", wraplength=1100).pack(
            anchor="w", pady=(4, 0)
        )

    def show_frame(self) -> None:
        if self.kb is None:
            return
        instance = self._instance_by_name.get(self.frame_combo.get())
        if not instance:
            return
        response = self.kb.frame(instance)
        self.frame_tree.delete(*self.frame_tree.get_children())
        if not response.get("ok"):
            self.frame_info.config(text=str(response.get("error")))
            return
        self.frame_info.config(
            text=f"Фрейм: {response['frame']}        "
            f"Цепочка наследования: {' -> '.join(response['ancestors'])}"
        )
        for slot in response["slots"]:
            self.frame_tree.insert(
                "",
                "end",
                text=slot["slot"],
                values=(str(slot["value"]), slot["origin_text"]),
                tags=(slot["origin"],),
            )

    # ------------------------------------------------------------------
    # Вкладка "О системе"
    # ------------------------------------------------------------------

    def _build_about_tab(self) -> None:
        tab = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab, text="О системе")
        self.about_text = ScrolledText(tab, wrap="word")
        self.about_text.pack(fill="both", expand=True)

    def _fill_about(self) -> None:
        if self.kb is None:
            return
        statistics = self.kb.statistics().get("statistics", {})
        names = {
            "categories": "Категорий продуктов",
            "products": "Продуктов",
            "recipes": "Рецептов",
            "ingredients": "Записей об ингредиентах",
            "steps": "Технологических шагов",
            "equipment": "Видов инвентаря",
            "diets": "Диет",
            "substitutions": "Правил замены продуктов",
            "incompatibilities": "Пар несовместимости",
            "flavors": "Вкусовых характеристик",
            "frames": "Фреймов",
            "productions": "Продукционных правил",
        }
        self.about_text.delete("1.0", "end")
        write = self.about_text.insert
        write("end", "Система рецептов и кулинарных рекомендаций\n")
        write("end", "Вариант 30. Курсовая работа по дисциплине \"Языки инженерии знаний\"\n")
        write("end", "=" * 74 + "\n\n")
        write("end", "СОСТАВ БАЗЫ ЗНАНИЙ\n")
        for key, name in names.items():
            write("end", f"  {name:<34}{statistics.get(key, 0)}\n")
        write("end", "\nПРИМЕНЕННЫЕ МОДЕЛИ ПРЕДСТАВЛЕНИЯ ЗНАНИЙ\n")
        write("end", "  - логические правила (Prolog, обратный вывод);\n")
        write("end", "  - продукционные правила (прямой вывод до неподвижной точки);\n")
        write("end", "  - фреймы с наследованием слотов и присоединенными процедурами;\n")
        write("end", "  - семантическая сеть (проекция базы знаний на граф понятий);\n")
        write("end", "  - онтология OWL с проверкой DL-ризонером HermiT.\n")
        write("end", "\nМЕХАНИЗМЫ ВЫВОДА\n")
        write("end", "  - обратный вывод: что можно приготовить и почему;\n")
        write("end", "  - прямой вывод: какие заключения следуют из состояния кладовой;\n")
        write("end", "  - метаинтерпретатор: дерево доказательства для объяснений;\n")
        write("end", "  - гибридный вывод: логический фильтр плюс модель предпочтений.\n")
        write("end", "\nЗАМЕРЫ ВРЕМЕНИ ВЫПОЛНЕНИЯ ЗАПРОСОВ\n")
        for name, stat in sorted(self.kb.query_stats.items(), key=lambda item: -item[1].total_ms):
            write(
                "end",
                f"  {name:<30}вызовов {stat.calls:>4}, "
                f"среднее {stat.mean_ms:>7.2f} мс, максимум {stat.max_ms:>7.2f} мс\n",
            )


def main() -> int:
    application = Application()
    application.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
