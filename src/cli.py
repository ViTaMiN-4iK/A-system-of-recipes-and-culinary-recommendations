"""Консольный интерфейс системы рецептов и кулинарных рекомендаций.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Интерфейс не содержит никаких знаний о предметной области: он только
собирает сведения о пользователе, передает их в базу знаний и
отображает результат вывода. Все решения - какие блюда доступны, что
чем заменить, почему блюдо отклонено - принимаются правилами на Prolog.
Это следствие выбранной архитектуры: знания о предметной области
сосредоточены в базе знаний, а не размазаны по прикладному коду.

Запуск:  python src/cli.py
"""

from __future__ import annotations

import sys
import textwrap
from pathlib import Path
from typing import Any, Callable, Sequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from hybrid import DEFAULT_ALPHA, HybridRecommender  # noqa: E402
from prolog_bridge import KnowledgeBase, PrologUnavailableError  # noqa: E402

WIDTH = 78


# =====================================================================
# Вспомогательный вывод
# =====================================================================


def rule(char: str = "-") -> None:
    print(char * WIDTH)


def title(text: str) -> None:
    print()
    rule("=")
    print(f" {text}")
    rule("=")


def section(text: str) -> None:
    print()
    print(text)
    rule()


def wrapped(text: str, indent: str = "  ") -> None:
    for line in textwrap.wrap(str(text), WIDTH - len(indent)) or [""]:
        print(f"{indent}{line}")


def lines_out(lines: Sequence[str], indent: str = "  ") -> None:
    for line in lines:
        wrapped(line, indent)


def plural(number: int, one: str, few: str, many: str) -> str:
    """Согласовать существительное с числительным по правилам русского языка."""
    hundreds = abs(number) % 100
    units = abs(number) % 10
    if 11 <= hundreds <= 14:
        word = many
    elif units == 1:
        word = one
    elif 2 <= units <= 4:
        word = few
    else:
        word = many
    return f"{number} {word}"


def portions_text(number: int) -> str:
    return plural(number, "порция", "порции", "порций")


def minutes_text(number: int) -> str:
    return plural(number, "минута", "минуты", "минут")


def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    return answer or default


def ask_int(prompt: str, default: int) -> int:
    while True:
        answer = ask(prompt, str(default))
        try:
            return int(answer)
        except ValueError:
            print("  Нужно целое число.")


def ask_choice(prompt: str, options: dict[str, str], default: str) -> str:
    print(f"{prompt}:")
    for key, name in options.items():
        print(f"  {key} - {name}")
    while True:
        answer = ask("Выбор", default)
        if answer in options:
            return answer
        print("  Нет такого варианта.")


def ask_many(prompt: str, options: dict[str, str], current: Sequence[str]) -> list[str]:
    """Выбор нескольких элементов по номерам через запятую."""
    keys = list(options)
    print(f"{prompt} (номера через запятую, пустой ввод - ничего):")
    for index, key in enumerate(keys, 1):
        mark = "x" if key in current else " "
        print(f"  [{mark}] {index:>2}. {options[key]}")
    answer = ask("Номера", "")
    if not answer:
        return []
    chosen: list[str] = []
    for part in answer.replace(";", ",").split(","):
        part = part.strip()
        if not part.isdigit():
            continue
        index = int(part)
        if 1 <= index <= len(keys):
            chosen.append(keys[index - 1])
    return chosen


# =====================================================================
# Приложение
# =====================================================================


class ConsoleApplication:
    def __init__(self) -> None:
        print("Загрузка базы знаний на Prolog...")
        self.kb = KnowledgeBase()
        self.catalog = self.kb.catalog()
        self.recommender = HybridRecommender(self.kb)
        self.alpha = DEFAULT_ALPHA
        self.taste_weights: dict[str, float] | None = None

        self.products = {row["id"]: row for row in self.catalog["products"]}
        self.recipes = {row["id"]: row for row in self.catalog["recipes"]}
        self.diets = {row["id"]: row["name"] for row in self.catalog["diets"]}
        self.allergens = {row["id"]: row["name"] for row in self.catalog["allergens"]}
        self.equipment = {row["id"]: row["name"] for row in self.catalog["equipment"]}
        self.skills = {row["id"]: row["name"] for row in self.catalog["skills"]}

        statistics = self.kb.statistics().get("statistics", {})
        print(
            f"База знаний загружена: {statistics.get('recipes')} рецептов, "
            f"{statistics.get('products')} продуктов, "
            f"{statistics.get('productions')} продукционных правил."
        )
        if self.recommender.model_available:
            print("Модель предпочтений загружена: доступен гибридный вывод.")
        else:
            print(
                "Модель предпочтений не обучена (выполните python src/ml_model.py) - "
                "система работает в чисто экспертном режиме."
            )

    # ------------------------------------------------------------------
    def run(self) -> int:
        actions: dict[str, tuple[str, Callable[[], None]]] = {
            "1": ("Показать профиль", self.show_profile),
            "2": ("Настроить профиль", self.configure_profile),
            "3": ("Что приготовить (рекомендации)", self.show_recommendations),
            "4": ("Разбор всех блюд базы знаний", self.show_survey),
            "5": ("Карточка блюда", self.show_recipe_card),
            "6": ("Почему блюдо не рекомендовано", self.show_rejection),
            "7": ("Дерево логического вывода", self.show_proof),
            "8": ("Прямой (продукционный) вывод", self.show_forward_chain),
            "9": ("Фреймовое описание объекта", self.show_frame),
            "10": ("Масштабирование рецепта и список покупок", self.show_scaling),
            "11": ("Проверка совместимости меню", self.show_menu_check),
            "12": ("Статистика базы знаний", self.show_statistics),
            "13": ("Замеры времени выполнения запросов", self.show_timing),
        }

        while True:
            title("Система рецептов и кулинарных рекомендаций. Вариант 30")
            for key, (name, _) in actions.items():
                print(f"  {key:>2}. {name}")
            print("   0. Выход")
            rule()
            choice = ask("Выбор", "3")
            if choice == "0":
                print("Работа завершена.")
                return 0
            action = actions.get(choice)
            if action is None:
                print("Нет такого пункта меню.")
                continue
            try:
                action[1]()
            except KeyboardInterrupt:
                print("\nДействие прервано.")
            except Exception as error:  # pragma: no cover - защита интерфейса
                print(f"Ошибка выполнения: {error}")
            input("\nНажмите Enter для продолжения...")

    # ------------------------------------------------------------------
    # Профиль
    # ------------------------------------------------------------------

    def show_profile(self) -> None:
        profile = self.kb.profile()
        title("Профиль пользователя")
        section("Кладовая")
        items = profile.get("products", [])
        if not items:
            print("  пусто")
        else:
            for row in sorted(items, key=lambda item: item["name"]):
                qty = row["qty"]
                amount = "в достатке" if qty == "unlimited" else f"{qty}"
                print(f"  {row['name']:<30}{amount}")

        section("Инвентарь")
        wrapped(", ".join(row["name"] for row in profile.get("equipment", [])) or "нет")

        section("Ограничения")
        diets = ", ".join(row["name"] for row in profile.get("diets", [])) or "нет"
        allergens = ", ".join(row["name"] for row in profile.get("allergens", [])) or "нет"
        disliked = ", ".join(row["name"] for row in profile.get("disliked", [])) or "нет"
        print(f"  Диеты:               {diets}")
        print(f"  Аллергены:           {allergens}")
        print(f"  Нелюбимые продукты:  {disliked}")
        print(f"  Уровень навыка:      {profile.get('skill_name')}")
        print(f"  Лимит времени:       {profile.get('time_limit')} мин")
        print(f"  Число порций:        {profile.get('portions')}")
        print(f"  Сезон:               {profile.get('season_name')}")

    def configure_profile(self) -> None:
        title("Настройка профиля")
        print("  1 - загрузить профиль по умолчанию")
        print("  2 - изменить кладовую")
        print("  3 - изменить инвентарь")
        print("  4 - изменить диеты и аллергены")
        print("  5 - изменить навык, время и порции")
        print("  6 - изменить сезон")
        print("  7 - настроить вкусовые предпочтения (для модели)")
        print("  8 - изменить коэффициент доверия правилам (alpha)")
        print("  0 - назад")
        choice = ask("Выбор", "1")

        if choice == "1":
            self.kb.load_default_profile()
            print("Профиль по умолчанию загружен.")
        elif choice == "2":
            self.configure_pantry()
        elif choice == "3":
            names = {key: name for key, name in self.equipment.items()}
            current = [row["id"] for row in self.kb.profile().get("equipment", [])]
            self.kb.set_equipment(ask_many("Доступный инвентарь", names, current))
            print("Инвентарь обновлен.")
        elif choice == "4":
            current_diets = [row["id"] for row in self.kb.profile().get("diets", [])]
            self.kb.set_diets(ask_many("Диеты", self.diets, current_diets))
            current_allergens = [row["id"] for row in self.kb.profile().get("allergens", [])]
            self.kb.set_allergens(ask_many("Аллергены", self.allergens, current_allergens))
            print("Ограничения обновлены.")
        elif choice == "5":
            skill = ask_choice("Уровень кулинарного навыка", self.skills, "amateur")
            self.kb.set_skill(skill)
            self.kb.set_time_limit(ask_int("Лимит времени, минут", 90))
            self.kb.set_portions(ask_int("Требуемое число порций", 4))
            print("Параметры обновлены.")
        elif choice == "6":
            seasons = {
                "spring": "весна",
                "summer": "лето",
                "autumn": "осень",
                "winter": "зима",
            }
            self.kb.set_season(ask_choice("Сезон", seasons, "autumn"))
            print("Сезон установлен.")
        elif choice == "7":
            self.configure_tastes()
        elif choice == "8":
            value = ask("Коэффициент alpha от 0 до 1", f"{self.alpha:.2f}")
            try:
                alpha = float(value.replace(",", "."))
            except ValueError:
                print("  Нужно число.")
                return
            self.alpha = min(1.0, max(0.0, alpha))
            print(
                f"Установлено alpha = {self.alpha:.2f}: "
                f"{self.alpha * 100:.0f} процентов оценки дают правила, "
                f"{(1 - self.alpha) * 100:.0f} процентов - модель предпочтений."
            )

    def configure_pantry(self) -> None:
        """Набор кладовой по категориям продуктов."""
        categories: dict[str, list[dict[str, Any]]] = {}
        for row in self.products.values():
            categories.setdefault(row["category_name"], []).append(row)

        current = {row["id"] for row in self.kb.profile().get("products", [])}
        selected: list[str] = []

        print("\nОтметьте продукты по категориям. Пустой ввод - пропустить категорию.")
        for category_name in sorted(categories):
            rows = sorted(categories[category_name], key=lambda item: item["name"])
            options = {row["id"]: row["name"] for row in rows}
            chosen = ask_many(f"\n{category_name}", options, sorted(current & set(options)))
            selected.extend(chosen)

        if not selected:
            print("Ничего не выбрано, кладовая не изменена.")
            return
        self.kb.set_pantry({product: None for product in selected})
        print(f"Кладовая обновлена: {len(selected)} продуктов.")

    def configure_tastes(self) -> None:
        """Вкусовые предпочтения для статистической модели."""
        titles = {
            "sweet": "сладкий",
            "sour": "кислый",
            "salty": "соленый",
            "bitter": "горький",
            "umami": "умами",
            "spicy": "острый",
        }
        print("\nОцените каждый вкус от -1 (не люблю) до 1 (люблю).")
        weights: dict[str, float] = {}
        for taste, name in titles.items():
            raw = ask(f"  {name}", "0")
            try:
                weights[taste] = min(1.0, max(-1.0, float(raw.replace(",", "."))))
            except ValueError:
                weights[taste] = 0.0
        self.taste_weights = weights
        print("Вкусовые предпочтения сохранены.")

    # ------------------------------------------------------------------
    # Рекомендации
    # ------------------------------------------------------------------

    def show_recommendations(self) -> None:
        limit = ask_int("Сколько блюд показать", 5)
        title("Рекомендации")
        items = self.recommender.recommend(limit, self.taste_weights, alpha=self.alpha)
        if not items:
            print("Из имеющихся продуктов без замен приготовить нечего.")
            self.show_alternatives()
            return

        for position, item in enumerate(items, 1):
            section(f"{position}. {item.name}  -  {item.hybrid_score:.1f} из 100")
            card = item.card
            print(
                f"  Время: {minutes_text(card['time'])} ({card['time_class_name']}), "
                f"сложность: {card['difficulty_name']}, "
                f"{portions_text(card['portions'])}, {card['kcal']} ккал на порцию"
            )
            print(
                f"  Оценка правил: {item.prolog_score:.1f}; "
                f"оценка модели: {item.ml_rating:.1f} из 5"
            )
            print()
            lines_out(item.explanation)

    def show_alternatives(self) -> None:
        survey = self.kb.survey()
        with_subs = [row for row in survey["recipes"] if row["status"] == "with_substitution"]
        nearly = [row for row in survey["recipes"] if row["status"] == "nearly"]

        if with_subs:
            section("Доступно при замене продуктов")
            for row in with_subs:
                print(f"  {row['name']}")
        if nearly:
            section("Почти доступно - не хватает немного")
            for row in nearly:
                missing = ", ".join(item["name"] for item in row["missing"])
                print(f"  {row['name']:<40}купить: {missing}")
        if not with_subs and not nearly:
            print("  Подходящих блюд не нашлось даже с заменами.")
            print("  Попробуйте ослабить ограничения: увеличить лимит времени")
            print("  или добавить продукты в кладовую.")

    def show_survey(self) -> None:
        title("Разбор всех блюд базы знаний")
        survey = self.kb.survey()
        groups: dict[str, list[dict[str, Any]]] = {}
        for row in survey["recipes"]:
            groups.setdefault(row["status"], []).append(row)

        order = [
            ("available", "Можно приготовить"),
            ("with_substitution", "Можно приготовить с заменой продуктов"),
            ("nearly", "Почти доступно"),
            ("rejected", "Недоступно"),
        ]
        for status, heading in order:
            rows = groups.get(status, [])
            if not rows:
                continue
            section(f"{heading} ({len(rows)})")
            for row in sorted(rows, key=lambda item: -item["score"]):
                print(f"  {row['name']:<42}{row['score']:>6.1f}")
                if row["missing"]:
                    wrapped(
                        "купить: " + ", ".join(item["name"] for item in row["missing"]),
                        "      ",
                    )
                elif row["reason"]:
                    wrapped(row["reason"], "      ")

    # ------------------------------------------------------------------
    # Разбор отдельного блюда
    # ------------------------------------------------------------------

    def pick_recipe(self) -> str | None:
        rows = sorted(self.recipes.values(), key=lambda item: item["name"])
        print()
        for index, row in enumerate(rows, 1):
            print(f"  {index:>2}. {row['name']}")
        answer = ask("Номер блюда", "")
        if not answer.isdigit():
            return None
        index = int(answer)
        if 1 <= index <= len(rows):
            return rows[index - 1]["id"]
        return None

    def show_recipe_card(self) -> None:
        recipe_id = self.pick_recipe()
        if not recipe_id:
            print("Блюдо не выбрано.")
            return
        response = self.kb.card(recipe_id)
        if not response.get("ok"):
            print(response.get("error"))
            return
        recipe = response["recipe"]
        card = response["card"]

        title(recipe["name"])
        print(
            f"  Кухня: {recipe['cuisine']}, время: {minutes_text(recipe['time'])} "
            f"({recipe['time_class_name']}), сложность: {recipe['difficulty_name']}"
        )
        print(
            f"  Выход: {portions_text(recipe['portions'])}, "
            f"{recipe['kcal']} ккал на порцию"
        )
        suitable = recipe.get("suitable_diets", [])
        print(
            "  Подходит для диет: "
            + (", ".join(self.diets.get(d, d) for d in suitable) if suitable else "нет")
        )

        section("Ингредиенты")
        for item in recipe["ingredients"]:
            mark = {"key": "*", "spice": "+", "optional": " "}.get(item["role"], " ")
            print(
                f"  {mark} {item['product_name']:<28}"
                f"{item['qty']:>7} {item['unit_name']:<6}({item['role_name']})"
            )
        print("\n  * ключевой ингредиент, + специя")

        section("Приготовление")
        for step in recipe["steps"]:
            wrapped(f"{step['n']}. {step['text']} ({step['equipment_name']})")

        section("Требуемый инвентарь")
        wrapped(", ".join(item["name"] for item in recipe["equipment"]))

        section("Оценка в текущем профиле")
        print(f"  Логическая оценка: {card['score']} из 100")
        lines_out(card["explanation"])

    def show_rejection(self) -> None:
        recipe_id = self.pick_recipe()
        if not recipe_id:
            print("Блюдо не выбрано.")
            return
        response = self.kb.rejection(recipe_id)
        if not response.get("ok"):
            print(response.get("error"))
            return
        title(f"Почему: {response['name']}")
        lines_out(response["lines"])

    def show_proof(self) -> None:
        recipe_id = self.pick_recipe()
        if not recipe_id:
            print("Блюдо не выбрано.")
            return
        response = self.kb.proof(recipe_id)
        if not response.get("ok"):
            print(response.get("error"))
            return
        title(f"Дерево вывода цели can_cook для блюда {response['name']}")
        if response["proved"]:
            print(f"  Цель доказана. Глубина дерева: {response['depth']}, "
                  f"узлов: {response['size']}.")
        else:
            print("  Цель не доказана при текущем профиле.")
        print()
        for line in response["lines"]:
            print(f"  {line}")

    # ------------------------------------------------------------------
    # Прямой вывод и фреймы
    # ------------------------------------------------------------------

    def show_forward_chain(self) -> None:
        title("Прямой (продукционный) вывод")
        response = self.kb.forward_chain()
        print(
            f"  Итераций до неподвижной точки: {response['cycles']}, "
            f"выведено фактов: {response['fact_count']}."
        )

        section("Заключения")
        if response["report"]:
            for line in response["report"]:
                wrapped(line)
        else:
            print("  Содержательных заключений не выведено.")

        if ask("Показать полную трассу вывода (д/н)", "н").lower().startswith("д"):
            section("Трасса вывода")
            for step in response["trace"]:
                print(f"  итерация {step['cycle']}, правило {step['rule']}")
                wrapped(step["fact"], "    ")

        if ask("Показать перечень продукционных правил (д/н)", "н").lower().startswith("д"):
            section("Продукционные правила")
            for production in response["productions"]:
                print(f"  {production['id']}")
                wrapped(production["text"], "    ")

    def show_frame(self) -> None:
        print("\n  1 - блюдо")
        print("  2 - продукт")
        kind = ask("Выбор", "1")
        if kind == "2":
            rows = sorted(self.products.values(), key=lambda item: item["name"])
            for index, row in enumerate(rows, 1):
                print(f"  {index:>2}. {row['name']}")
            answer = ask("Номер продукта", "")
            if not answer.isdigit() or not 1 <= int(answer) <= len(rows):
                print("Объект не выбран.")
                return
            instance = rows[int(answer) - 1]["id"]
        else:
            picked = self.pick_recipe()
            if not picked:
                print("Объект не выбран.")
                return
            instance = picked

        response = self.kb.frame(instance)
        if not response.get("ok"):
            print(response.get("error"))
            return
        title(f"Фреймовое описание: {instance}")
        print(f"  Фрейм: {response['frame']}")
        print(f"  Цепочка наследования: {' -> '.join(response['ancestors'])}")
        section("Слоты")
        for slot in response["slots"]:
            value = str(slot["value"])
            if len(value) > 42:
                value = value[:39] + "..."
            print(f"  {slot['slot']:<18}{value:<44}{slot['origin_text']}")

    # ------------------------------------------------------------------
    # Масштабирование, покупки, меню
    # ------------------------------------------------------------------

    def show_scaling(self) -> None:
        recipe_id = self.pick_recipe()
        if not recipe_id:
            print("Блюдо не выбрано.")
            return
        wanted = ask_int("На сколько порций пересчитать", 8)
        response = self.kb.scale(recipe_id, wanted)
        if not response.get("ok"):
            print(response.get("error"))
            return

        title(f"{response['name']}: пересчет на {portions_text(wanted)}")
        print(
            f"  Исходный выход: {portions_text(response['base_portions'])}, "
            f"коэффициент пересчета: {response['factor']:.2f}"
        )
        print(
            "  Специи пересчитаны нелинейно (коэффициент в степени 0,7): "
            "при увеличении объема блюда вдвое количество соли и пряностей "
            "увеличивать вдвое нельзя."
        )
        section("Количества")
        for item in response["items"]:
            print(
                f"  {item['product_name']:<30}{item['qty']:>8} {item['unit_name']:<6}"
                f"({item['role_name']})"
            )

        shopping = self.kb.shopping(recipe_id, wanted)
        section("Список покупок")
        lines_out(shopping.get("lines", []))

    def show_menu_check(self) -> None:
        title("Проверка совместимости меню")
        rows = sorted(self.recipes.values(), key=lambda item: item["name"])
        options = {row["id"]: row["name"] for row in rows}
        chosen = ask_many("Выберите блюда для меню", options, [])
        if len(chosen) < 2:
            print("Для проверки нужно минимум два блюда.")
            return
        response = self.kb.menu(chosen)
        if not response.get("ok"):
            print(response.get("error"))
            return
        section("Состав меню")
        for item in response["recipes"]:
            print(f"  {item['name']}")
        print(f"\n  Суммарная калорийность порций: {response['total_kcal']} ккал")
        section("Вердикт")
        print(f"  {response['verdict']}")
        for conflict in response["conflicts"]:
            wrapped(
                f"{conflict['first_recipe_name']} и {conflict['second_recipe_name']}: "
                f"{conflict['first_product_name']} и {conflict['second_product_name']} - "
                f"{conflict['reason']}"
            )

    # ------------------------------------------------------------------
    # Служебное
    # ------------------------------------------------------------------

    def show_statistics(self) -> None:
        title("Статистика базы знаний")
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
        for key, name in names.items():
            print(f"  {name:<34}{statistics.get(key, 0)}")

    def show_timing(self) -> None:
        title("Замеры времени выполнения запросов")
        stats = self.kb.query_stats
        if not stats:
            print("  Замеров пока нет.")
            return
        header = f"  {'Запрос':<28}{'Вызовов':>9}{'Среднее':>11}{'Мин':>9}{'Макс':>9}"
        print(header)
        rule()
        for name, stat in sorted(stats.items(), key=lambda item: -item[1].total_ms):
            print(
                f"  {name:<28}{stat.calls:>9}{stat.mean_ms:>10.2f}м"
                f"{stat.min_ms:>8.2f}м{stat.max_ms:>8.2f}м"
            )
        print("\n  Время указано в миллисекундах.")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    try:
        application = ConsoleApplication()
    except PrologUnavailableError as error:
        print(error)
        return 1
    except FileNotFoundError as error:
        print(error)
        return 1
    try:
        return application.run()
    except (KeyboardInterrupt, EOFError):
        print("\nРабота завершена.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
