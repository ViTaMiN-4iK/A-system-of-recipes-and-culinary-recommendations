"""Прогон тестовых сценариев и запись протоколов работы системы.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Скрипт выполняет десять сценариев, каждый из которых проверяет свою
группу правил базы знаний, и сохраняет протоколы в docs/listings.
Протоколы включаются в пояснительную записку как примеры работы
системы: они получены прогоном настоящей системы, а не набраны
вручную, и пересобираются одной командой после любой правки правил.

Каждый сценарий описан тройкой: что проверяется, что ожидается,
что получено фактически. Несовпадение ожидаемого и фактического
выводится явно и помечается как расхождение.

Запуск:  python tools/make_transcripts.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

LISTINGS_DIR = PROJECT_ROOT / "docs" / "listings"
RESULTS_PATH = PROJECT_ROOT / "data" / "scenarios.json"

from hybrid import HybridRecommender  # noqa: E402
from prolog_bridge import KnowledgeBase  # noqa: E402

WIDTH = 76


class Transcript:
    """Накопитель текста протокола."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def write(self, text: str = "") -> None:
        self.lines.append(text)

    def rule(self, char: str = "-") -> None:
        self.lines.append(char * WIDTH)

    def header(self, text: str) -> None:
        self.rule("=")
        self.write(text)
        self.rule("=")

    def section(self, text: str) -> None:
        self.write()
        self.write(text)
        self.rule()

    def table(self, rows: list[tuple[str, ...]], widths: tuple[int, ...]) -> None:
        for row in rows:
            self.write("".join(str(cell).ljust(width) for cell, width in zip(row, widths)))

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


class ScenarioRunner:
    def __init__(self) -> None:
        self.kb = KnowledgeBase()
        self.recommender = HybridRecommender(self.kb)
        self.catalog = self.kb.catalog()
        self.results: list[dict[str, Any]] = []
        LISTINGS_DIR.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    def record(
        self,
        number: int,
        name: str,
        checks: str,
        expected: str,
        actual: str,
        passed: bool,
        transcript: Transcript,
    ) -> None:
        file_name = f"scenario_{number:02d}.txt"
        (LISTINGS_DIR / file_name).write_text(transcript.text(), encoding="utf-8")
        self.results.append(
            {
                "number": number,
                "name": name,
                "checks": checks,
                "expected": expected,
                "actual": actual,
                "passed": passed,
                "listing": f"docs/listings/{file_name}",
            }
        )
        verdict = "совпадает" if passed else "РАСХОЖДЕНИЕ"
        print(f"  Сценарий {number:>2}. {name:<46}{verdict}")

    # ------------------------------------------------------------------
    def profile_block(self, transcript: Transcript) -> None:
        profile = self.kb.profile()
        transcript.section("Профиль пользователя")
        pantry = ", ".join(sorted(row["name"] for row in profile["products"]))
        transcript.write(f"  Кладовая ({len(profile['products'])}): {pantry}")
        transcript.write(
            "  Инвентарь: " + ", ".join(row["name"] for row in profile["equipment"])
        )
        transcript.write(
            "  Диеты: " + (", ".join(row["name"] for row in profile["diets"]) or "нет")
        )
        transcript.write(
            "  Аллергены: " + (", ".join(row["name"] for row in profile["allergens"]) or "нет")
        )
        transcript.write(f"  Навык: {profile['skill_name']}")
        transcript.write(f"  Лимит времени: {profile['time_limit']} мин")
        transcript.write(f"  Сезон: {profile['season_name']}")

    def recommendations_block(self, transcript: Transcript, limit: int = 5) -> list[Any]:
        items = self.recommender.recommend(limit)
        transcript.section(f"Рекомендации системы (запрошено {limit})")
        if not items:
            transcript.write("  Подходящих блюд не найдено.")
            return items
        transcript.table(
            [("Блюдо", "Итог", "Правила", "Модель", "Время")],
            (42, 9, 10, 9, 8),
        )
        for item in items:
            transcript.table(
                [
                    (
                        item.name,
                        f"{item.hybrid_score:.1f}",
                        f"{item.prolog_score:.1f}",
                        f"{item.ml_rating:.1f}",
                        str(item.card["time"]),
                    )
                ],
                (42, 9, 10, 9, 8),
            )
        return items

    def survey_groups(self) -> dict[str, list[dict[str, Any]]]:
        survey = self.kb.survey()
        groups: dict[str, list[dict[str, Any]]] = {}
        for row in survey["recipes"]:
            groups.setdefault(row["status"], []).append(row)
        return groups

    # ==================================================================
    # Сценарии
    # ==================================================================

    def scenario_01(self) -> None:
        """Базовый сценарий: типовая кладовая без ограничений."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 1. Базовая работа системы")
        transcript.write("Проверяется: подбор блюд из имеющихся продуктов, расчет")
        transcript.write("интегральной оценки и формирование объяснения.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        self.profile_block(transcript)
        items = self.recommendations_block(transcript)

        if items:
            transcript.section(f"Обоснование первой рекомендации: {items[0].name}")
            for line in items[0].explanation:
                transcript.write(f"  {line}")

        groups = self.survey_groups()
        transcript.section("Распределение рецептов базы знаний по статусу")
        for status, title in (
            ("available", "можно приготовить"),
            ("with_substitution", "можно с заменой продуктов"),
            ("nearly", "почти доступно"),
            ("rejected", "недоступно"),
        ):
            transcript.write(f"  {title:<32}{len(groups.get(status, []))}")

        passed = bool(items) and len(groups.get("available", [])) >= 3
        self.record(
            1,
            "Базовая работа системы",
            "подбор блюд, оценка, объяснение",
            "непустой рейтинг, не менее трех доступных блюд",
            f"рекомендаций {len(items)}, доступных блюд {len(groups.get('available', []))}",
            passed,
            transcript,
        )

    def scenario_02(self) -> None:
        """Веганская диета отсекает блюда животного происхождения."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 2. Диетическое ограничение (веганская диета)")
        transcript.write("Проверяется: запрет на уровне категории распространяется")
        transcript.write("на все вложенные продукты через рекурсивный обход иерархии.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        before = {row["id"] for row in self.survey_groups().get("available", [])}

        self.kb.set_diets(["vegan"])
        self.profile_block(transcript)
        after = {row["id"] for row in self.survey_groups().get("available", [])}

        transcript.section("Изменение выдачи после включения веганской диеты")
        transcript.write(f"  Было доступно: {len(before)} блюд")
        transcript.write(f"  Стало доступно: {len(after)} блюд")
        removed = sorted(before - after)
        names = {row["id"]: row["name"] for row in self.catalog["recipes"]}
        for recipe_id in removed:
            transcript.write(f"  исключено: {names[recipe_id]}")

        transcript.section("Объяснение отказа по блюду \"Борщ\"")
        for line in self.kb.rejection("borsch")["lines"]:
            transcript.write(f"  {line}")

        transcript.section("Проверка наследования запрета по иерархии категорий")
        for product in ("chicken", "salmon", "egg", "milk", "honey", "potato"):
            response = self.kb.raw_query(f"forbidden_for_diet({product}, vegan)")
            product_name = next(
                row["name"] for row in self.catalog["products"] if row["id"] == product
            )
            verdict = "запрещен" if response else "разрешен"
            transcript.write(f"  {product_name:<24}{verdict}")

        meat_dishes = {"borsch", "beef_stew", "chicken_cutlets", "pasta_carbonara"}
        passed = not (meat_dishes & after) and len(after) < len(before)
        self.record(
            2,
            "Диетическое ограничение (веганская диета)",
            "наследование запрета по иерархии категорий",
            "мясные и молочные блюда исключены из выдачи",
            f"доступных блюд было {len(before)}, стало {len(after)}; "
            f"мясных блюд в выдаче: {len(meat_dishes & after)}",
            passed,
            transcript,
        )

    def scenario_03(self) -> None:
        """Аллергия - жесткое ограничение без права на замену."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 3. Аллергия как жесткое ограничение")
        transcript.write("Проверяется: блюдо с аллергеном исключается безусловно,")
        transcript.write("замена аллергенного продукта не предлагается.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        self.kb.set_diets([])
        self.kb.set_allergens(["eggs"])
        self.profile_block(transcript)

        groups = self.survey_groups()
        available = {row["id"] for row in groups.get("available", [])}
        with_subs = {row["id"] for row in groups.get("with_substitution", [])}
        egg_dishes = {"omelette", "shakshuka", "olivier", "apple_charlotte", "oat_pancake"}

        transcript.section("Блюда, содержащие яйца")
        names = {row["id"]: row["name"] for row in self.catalog["recipes"]}
        for recipe_id in sorted(egg_dishes):
            in_output = recipe_id in available or recipe_id in with_subs
            transcript.write(
                f"  {names[recipe_id]:<40}{'В ВЫДАЧЕ' if in_output else 'исключено'}"
            )

        transcript.section("Объяснение отказа по блюду \"Омлет с сыром\"")
        for line in self.kb.rejection("omelette")["lines"]:
            transcript.write(f"  {line}")

        passed = not (egg_dishes & (available | with_subs))
        self.record(
            3,
            "Аллергия как жесткое ограничение",
            "безусловное исключение блюд с аллергеном",
            "ни одно блюдо с яйцами не попадает в выдачу",
            f"блюд с яйцами в выдаче: {len(egg_dishes & (available | with_subs))}",
            passed,
            transcript,
        )

    def scenario_04(self) -> None:
        """Ограничение по времени приготовления."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 4. Жесткий лимит времени")
        transcript.write("Проверяется: блюда, не укладывающиеся в лимит, исключаются")
        transcript.write("независимо от того, насколько высокой была бы их оценка.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        self.kb.set_allergens([])
        self.kb.set_time_limit(15)
        self.profile_block(transcript)
        items = self.recommendations_block(transcript)

        transcript.section("Проверка соблюдения лимита")
        times = {row["id"]: row["time"] for row in self.catalog["recipes"]}
        violations = [item for item in items if times[item.recipe_id] > 15]
        for item in items:
            transcript.write(
                f"  {item.name:<42}{times[item.recipe_id]:>4} мин   "
                f"{'НАРУШЕНИЕ' if times[item.recipe_id] > 15 else 'в пределах лимита'}"
            )

        transcript.section("Причина отказа по блюду \"Борщ\" (120 минут)")
        for line in self.kb.rejection("borsch")["lines"]:
            transcript.write(f"  {line}")

        passed = not violations
        self.record(
            4,
            "Жесткий лимит времени",
            "отсечение блюд по времени приготовления",
            "в выдаче только блюда не дольше 15 минут",
            f"нарушений лимита: {len(violations)}",
            passed,
            transcript,
        )

    def scenario_05(self) -> None:
        """Нехватка инвентаря и низкий уровень навыка."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 5. Ограничения по инвентарю и навыку")
        transcript.write("Проверяется: потребность в инвентаре выводится из шагов")
        transcript.write("рецепта, а сложность сопоставляется с уровнем навыка.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        self.kb.set_time_limit(180)
        self.kb.set_equipment(["stove", "pot", "knife", "bowl"])
        self.kb.set_skill("novice")
        self.profile_block(transcript)

        groups = self.survey_groups()
        transcript.section("Доступные блюда при урезанном инвентаре")
        for row in groups.get("available", []):
            transcript.write(f"  {row['name']}")
        if not groups.get("available"):
            transcript.write("  нет")

        transcript.section("Примеры отказов")
        for recipe_id in ("hummus", "risotto_mushroom", "apple_charlotte"):
            response = self.kb.rejection(recipe_id)
            transcript.write(f"  {response['name']}:")
            for line in response["lines"][1:]:
                transcript.write(f"    {line}")

        transcript.section("Требуемый инвентарь выведен из технологических шагов")
        recipe = self.kb.recipe("hummus")["recipe"]
        for step in recipe["steps"]:
            transcript.write(f"  шаг {step['n']}: {step['text']} -> {step['equipment_name']}")
        transcript.write(
            "  итого требуется: "
            + ", ".join(item["name"] for item in recipe["equipment"])
        )

        rejected = {row["id"] for row in groups.get("rejected", [])}
        passed = "hummus" in rejected and "risotto_mushroom" in rejected
        self.record(
            5,
            "Ограничения по инвентарю и навыку",
            "вывод потребности в инвентаре, сопоставление сложности и навыка",
            "блюда, требующие блендера и высокой квалификации, исключены",
            f"хумус исключен: {'да' if 'hummus' in rejected else 'нет'}; "
            f"ризотто исключено: {'да' if 'risotto_mushroom' in rejected else 'нет'}",
            passed,
            transcript,
        )

    def scenario_06(self) -> None:
        """Подбор замены отсутствующему продукту."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 6. Замена отсутствующих продуктов")
        transcript.write("Проверяется: подбор замены по таблице с учетом контекста")
        transcript.write("блюда, а также запрет на замену, нарушающую ограничения.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        self.kb.set_equipment(["stove", "oven", "pan", "pot", "knife", "bowl", "grater", "blender"])
        self.kb.set_skill("amateur")
        self.kb.set_time_limit(120)
        self.kb.remove_pantry_item("sour_cream")
        self.kb.add_pantry_item("yogurt", 300)
        self.profile_block(transcript)

        transcript.section("План замены для блюда \"Салат Оливье\"")
        card = self.kb.card("olivier")["card"]
        if card["substitutions"]:
            for substitution in card["substitutions"]:
                transcript.write(
                    f"  вместо \"{substitution['from_name']}\" взять "
                    f"\"{substitution['to_name']}\", количество умножить на "
                    f"{substitution['ratio']} ({substitution['quality_name']})"
                )
        else:
            transcript.write("  замены не потребовались")
        substituted = bool(card["substitutions"])

        transcript.section("Замена не должна обходить диетическое ограничение")
        self.kb.set_diets(["vegan"])
        vegan_card = self.kb.card("olivier")
        reasons = self.kb.rejection("olivier")["lines"]
        transcript.write("  При веганской диете система не предлагает заменить")
        transcript.write("  запрещенный продукт разрешенным аналогом, а отклоняет блюдо:")
        for line in reasons:
            transcript.write(f"    {line}")
        self.kb.set_diets([])

        transcript.section("Штраф за замену в интегральной оценке")
        transcript.write(f"  Оценка блюда с заменой: {card['score']} из 100")
        transcript.write(
            f"  Доля штрафа за замены и конфликты: "
            f"{card['components']['penalty'] * 100:.1f} процента"
        )

        passed = substituted and card["substitutions"][0]["to"] == "yogurt"
        self.record(
            6,
            "Замена отсутствующих продуктов",
            "подбор замены, контекст блюда, запрет обхода ограничений",
            "сметана заменяется йогуртом, замена не обходит диету",
            f"замен подобрано: {len(card['substitutions'])}",
            passed,
            transcript,
        )

    def scenario_07(self) -> None:
        """Учет сезонности."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 7. Учет сезонности продуктов")
        transcript.write("Проверяется: сезонная оценка блюда меняется вместе с сезоном,")
        transcript.write("а продукты вне сезона перечисляются в объяснении.")

        self.kb.load_default_profile()
        self.kb.set_time_limit(150)

        transcript.section("Сезонная оценка одних и тех же блюд в разные сезоны")
        transcript.table([("Блюдо", "весна", "лето", "осень", "зима")], (42, 9, 9, 9, 9))
        values: dict[str, dict[str, float]] = {}
        for recipe_id in ("greek_salad", "borsch", "pumpkin_soup", "tomato_basil_salad"):
            row: dict[str, float] = {}
            for season in ("spring", "summer", "autumn", "winter"):
                self.kb.set_season(season)
                card = self.kb.card(recipe_id)["card"]
                row[season] = card["components"]["seasonal"]
            values[recipe_id] = row
            name = next(r["name"] for r in self.catalog["recipes"] if r["id"] == recipe_id)
            transcript.table(
                [
                    (
                        name,
                        f"{row['spring']:.2f}",
                        f"{row['summer']:.2f}",
                        f"{row['autumn']:.2f}",
                        f"{row['winter']:.2f}",
                    )
                ],
                (42, 9, 9, 9, 9),
            )

        transcript.section("Продукты вне сезона зимой для греческого салата")
        self.kb.set_season("winter")
        card = self.kb.card("greek_salad")["card"]
        for product in card["out_of_season"]:
            transcript.write(f"  {product['name']}")
        transcript.write("  Соответствующая строка объяснения:")
        for line in card["explanation"]:
            if "сезон" in line.lower():
                transcript.write(f"    {line}")

        self.kb.set_season("autumn")
        salad = values["greek_salad"]
        soup = values["pumpkin_soup"]
        passed = salad["summer"] > salad["winter"] and soup["winter"] >= soup["summer"]
        self.record(
            7,
            "Учет сезонности продуктов",
            "зависимость сезонной оценки от текущего сезона",
            "летний салат получает летом больше, тыквенный суп зимой не меньше",
            f"салат: лето {salad['summer']:.2f} против зимы {salad['winter']:.2f}; "
            f"суп: зима {soup['winter']:.2f} против лета {soup['summer']:.2f}",
            passed,
            transcript,
        )

    def scenario_08(self) -> None:
        """Масштабирование рецепта и список покупок."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 8. Масштабирование рецепта")
        transcript.write("Проверяется: линейный пересчет основных ингредиентов и")
        transcript.write("нелинейный пересчет специй, формирование списка покупок.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        # Часть продуктов убирается из кладовой намеренно: иначе список
        # покупок окажется пустым и сценарий не покажет его работу.
        for product in ("beef", "cabbage", "tomato_paste"):
            self.kb.remove_pantry_item(product)

        base = self.kb.scale("borsch", 6)
        doubled = self.kb.scale("borsch", 12)
        half = self.kb.scale("borsch", 3)

        transcript.section("Борщ: пересчет с 6 порций на 3 и на 12")
        transcript.table([("Продукт", "Роль", "3 порции", "6 порций", "12 порций")],
                         (26, 28, 11, 11, 11))
        by_product = {
            "half": {item["product"]: item["qty"] for item in half["items"]},
            "base": {item["product"]: item["qty"] for item in base["items"]},
            "doubled": {item["product"]: item["qty"] for item in doubled["items"]},
        }
        for item in base["items"]:
            product = item["product"]
            transcript.table(
                [
                    (
                        item["product_name"],
                        item["role_name"],
                        str(by_product["half"].get(product, "-")),
                        str(by_product["base"].get(product, "-")),
                        str(by_product["doubled"].get(product, "-")),
                    )
                ],
                (26, 28, 11, 11, 11),
            )

        salt_base = by_product["base"]["salt"]
        salt_doubled = by_product["doubled"]["salt"]
        beef_base = by_product["base"]["beef"]
        beef_doubled = by_product["doubled"]["beef"]

        transcript.section("Проверка нелинейности пересчета специй")
        transcript.write(
            f"  Говядина (основной ингредиент): {beef_base} -> {beef_doubled}, "
            f"коэффициент {beef_doubled / beef_base:.2f}"
        )
        transcript.write(
            f"  Соль (специя):                  {salt_base} -> {salt_doubled}, "
            f"коэффициент {salt_doubled / salt_base:.2f}"
        )
        transcript.write(
            "  При удвоении объема блюда количество соли увеличено лишь "
            f"в {salt_doubled / salt_base:.2f} раза:"
        )
        transcript.write(
            "  интенсивность восприятия вкуса растет медленнее массы продукта."
        )

        transcript.section("Список покупок для борща на 12 порций")
        for line in self.kb.shopping("borsch", 12)["lines"]:
            transcript.write(f"  {line}")

        passed = (
            abs(beef_doubled / beef_base - 2.0) < 0.01
            and 1.0 < salt_doubled / salt_base < 2.0
        )
        self.record(
            8,
            "Масштабирование рецепта",
            "линейный и нелинейный пересчет количеств",
            "основные ингредиенты удваиваются, специи растут медленнее",
            f"коэффициент для мяса {beef_doubled / beef_base:.2f}, "
            f"для соли {salt_doubled / salt_base:.2f}",
            passed,
            transcript,
        )

    def scenario_09(self) -> None:
        """Прямой вывод: заключения из состояния кладовой."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 9. Прямой (продукционный) вывод")
        transcript.write("Проверяется: достижение неподвижной точки, многоуровневый")
        transcript.write("вывод и фиксация источника каждого выведенного факта.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")
        self.kb.add_pantry_item("champignon", 200)
        self.kb.add_pantry_item("spinach", 150)
        self.profile_block(transcript)

        response = self.kb.forward_chain()
        transcript.section("Результат прямого вывода")
        transcript.write(f"  Итераций до неподвижной точки: {response['cycles']}")
        transcript.write(f"  Выведено фактов: {response['fact_count']}")

        transcript.section("Содержательные заключения")
        for line in response["report"]:
            transcript.write(f"  {line}")

        transcript.section("Трасса вывода по итерациям")
        by_cycle: dict[int, list[str]] = {}
        for step in response["trace"]:
            by_cycle.setdefault(step["cycle"], []).append(
                f"[{step['rule']}] {step['fact']}"
            )
        for cycle in sorted(by_cycle):
            transcript.write(f"  Итерация {cycle}:")
            for line in by_cycle[cycle]:
                transcript.write(f"    {line}")

        transcript.section("Продукционные правила базы знаний")
        for production in response["productions"]:
            transcript.write(f"  {production['id']:<5}{production['text']}")

        multilevel = max(by_cycle) if by_cycle else 0
        passed = response["cycles"] >= 2 and multilevel >= 2
        self.record(
            9,
            "Прямой (продукционный) вывод",
            "неподвижная точка, многоуровневый вывод, трасса",
            "не менее двух итераций, есть факты, выведенные не на первой",
            f"итераций {response['cycles']}, максимальный номер итерации {multilevel}",
            passed,
            transcript,
        )

    def scenario_10(self) -> None:
        """Совместимость блюд в составе меню."""
        transcript = Transcript()
        transcript.header("СЦЕНАРИЙ 10. Пищевая совместимость в составе меню")
        transcript.write("Проверяется: конфликт выявляется между блюдами меню, даже")
        transcript.write("если каждое блюдо по отдельности бесконфликтно.")

        self.kb.load_default_profile()
        self.kb.set_season("autumn")

        transcript.section("Проверка отдельных блюд")
        for recipe_id in ("omelette", "cod_steamed"):
            card = self.kb.card(recipe_id)["card"]
            name = card["name"]
            transcript.write(
                f"  {name:<34}конфликтов внутри блюда: {len(card['conflicts'])}"
            )

        transcript.section("Проверка меню из этих же блюд")
        bad = self.kb.menu(["omelette", "cod_steamed"])
        transcript.write(f"  Вердикт: {bad['verdict']}")
        for conflict in bad["conflicts"]:
            transcript.write(
                f"    {conflict['first_recipe_name']} и {conflict['second_recipe_name']}: "
                f"{conflict['first_product_name']} и {conflict['second_product_name']}"
            )
            transcript.write(f"      причина: {conflict['reason']}")

        transcript.section("Совместимое меню")
        good = self.kb.menu(["borsch", "greek_salad"])
        transcript.write(f"  Состав: " + ", ".join(row["name"] for row in good["recipes"]))
        transcript.write(f"  Вердикт: {good['verdict']}")
        transcript.write(f"  Суммарная калорийность порций: {good['total_kcal']} ккал")

        passed = bad["conflict_count"] > 0 and good["conflict_count"] == 0
        self.record(
            10,
            "Пищевая совместимость в составе меню",
            "выявление конфликта между блюдами меню",
            "конфликтное меню отмечено, совместимое признано корректным",
            f"конфликтов в первом меню {bad['conflict_count']}, "
            f"во втором {good['conflict_count']}",
            passed,
            transcript,
        )

    # ==================================================================
    def run(self) -> int:
        scenarios: list[Callable[[], None]] = [
            self.scenario_01,
            self.scenario_02,
            self.scenario_03,
            self.scenario_04,
            self.scenario_05,
            self.scenario_06,
            self.scenario_07,
            self.scenario_08,
            self.scenario_09,
            self.scenario_10,
        ]
        print("Прогон тестовых сценариев:")
        for scenario in scenarios:
            scenario()

        self.kb.load_default_profile()
        failed = [row for row in self.results if not row["passed"]]
        RESULTS_PATH.parent.mkdir(parents=True, exist_ok=True)
        RESULTS_PATH.write_text(
            json.dumps(self.results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print()
        print(f"Сценариев выполнено: {len(self.results)}, расхождений: {len(failed)}")
        print(f"Протоколы сохранены: {LISTINGS_DIR}")
        print(f"Сводка сохранена:    {RESULTS_PATH}")
        return 0 if not failed else 1


def prolog_demo_transcript() -> None:
    """Протокол работы базы знаний непосредственно в SWI-Prolog.

    Вывод НЕ читается из стандартного потока процесса. На Windows
    SWI-Prolog кодирует перенаправленный поток в однобайтовой кодировке
    системы, и попытка прочитать его как UTF-8 необратимо портит
    кириллицу: каждый непрошедший байт заменяется на знак замены,
    и восстановить исходный текст из результата уже нельзя.

    Поэтому Prolog сам открывает файл с явно заданной кодировкой utf8
    и направляет вывод демонстрационного сценария туда. Промежуточный
    файл кладется во временный каталог: путь к нему заведомо не
    содержит кириллицы, которая в аргументах командной строки
    на Windows переживает передачу не всегда.
    """
    import tempfile

    from app import find_swipl

    swipl = find_swipl()
    if swipl is None:
        print("SWI-Prolog не найден, протокол консоли не снят.")
        return

    temp_path = Path(tempfile.gettempdir()) / "kb_demo_output.txt"
    sink = str(temp_path).replace("\\", "/")
    goal = (
        f"open('{sink}', write, Sink, [encoding(utf8)]), "
        "set_output(Sink), demo, close(Sink)"
    )

    result = subprocess.run(
        [
            str(swipl),
            "-q",
            "-g",
            goal,
            "-t",
            "halt",
            str(PROJECT_ROOT / "kb" / "main.pl"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if not temp_path.is_file():
        print(f"Протокол консоли SWI-Prolog не снят: {result.stderr.strip()[:200]}")
        return

    body = temp_path.read_text(encoding="utf-8")
    temp_path.unlink(missing_ok=True)

    text = (
        "Протокол работы базы знаний в среде SWI-Prolog\n"
        "Команда: swipl -q -g demo -t halt kb/main.pl\n"
        + "=" * WIDTH
        + "\n"
        + body
    )
    (LISTINGS_DIR / "prolog_demo.txt").write_text(text, encoding="utf-8")
    print(f"Протокол консоли SWI-Prolog сохранен: {LISTINGS_DIR / 'prolog_demo.txt'}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    LISTINGS_DIR.mkdir(parents=True, exist_ok=True)
    code = ScenarioRunner().run()
    print()
    prolog_demo_transcript()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
