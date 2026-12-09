"""Онтология предметной области в формате OWL и ее проверка DL-ризонером.

Вариант 30. Система рецептов и кулинарных рекомендаций.
Курсовая работа по дисциплине "Языки инженерии знаний".

ЗАЧЕМ ОНТОЛОГИЯ, ЕСЛИ ЕСТЬ БАЗА ЗНАНИЙ НА PROLOG

Prolog и OWL решают задачу представления знаний по-разному, и здесь
это различие используется осознанно - как взаимная проверка.

Prolog работает в предположении ЗАМКНУТОГО МИРА: все, что не выводится
из базы знаний, считается ложным. Правило "блюдо совместимо с веганской
диетой, если среди его ингредиентов нет запрещенных" опирается на
отрицание по неудаче и дает ответ немедленно.

OWL работает в предположении ОТКРЫТОГО МИРА: отсутствие сведений не
означает отрицания. Утверждение "у борща нет ингредиентов из категории
животного белка" из перечисления ингредиентов НЕ следует - возможно,
о каких-то ингредиентах просто не записано. Поэтому перед запуском
ризонера мир приходится явно замыкать (owlready2.close_world), и это
замыкание - отдельное содержательное действие, а не техническая
формальность.

Зато OWL дает то, чего нет в Prolog: классы определяются не правилами,
а ЛОГИЧЕСКИМИ ВЫРАЖЕНИЯМИ над другими классами, и принадлежность
индивида классу вычисляет ризонер. Класс веганских блюд здесь
определен аксиомой эквивалентности

    VeganDish = Dish and not (hasIngredient some AnimalProtein)
                     and not (hasIngredient some Dairy)
                     and not (hasIngredient value honey)

Ризонер HermiT сам относит к этому классу те блюда, которые ему
соответствуют. Совпадение результата с выводом Prolog служит
независимой проверкой: две разные машины вывода, работающие по разным
принципам, должны дать одинаковую классификацию блюд по диетам.
Расхождение означало бы ошибку в одной из формализаций.

Полученный файл онтологии открывается в редакторе Protege.
"""

from __future__ import annotations

import json
import sys
import types
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

ONTOLOGY_IRI = "http://tsu.ru/ontologies/recipes.owl"
ONTOLOGY_PATH = PROJECT_ROOT / "data" / "recipes.owl"
ONTOLOGY_DATA_PATH = PROJECT_ROOT / "data" / "ontology_source.json"
COMPARISON_PATH = PROJECT_ROOT / "data" / "ontology_comparison.json"


def _camel(identifier: str) -> str:
    """Идентификатор базы знаний в имя класса OWL: root_vegetable -> RootVegetable."""
    return "".join(part.capitalize() for part in identifier.split("_"))


def load_source(kb: Any | None = None) -> dict[str, Any]:
    """Выгрузка базы знаний в нейтральной форме (запрос ontology к JSON-API)."""
    if kb is not None:
        response = kb.ontology_data()
        if response.get("ok"):
            ONTOLOGY_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
            ONTOLOGY_DATA_PATH.write_text(
                json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return response
    if ONTOLOGY_DATA_PATH.is_file():
        return json.loads(ONTOLOGY_DATA_PATH.read_text(encoding="utf-8"))
    raise RuntimeError("Данные для онтологии недоступны: подключите базу знаний")


def build_ontology(
    source: dict[str, Any],
    role_aware: bool = True,
    world: Any | None = None,
):
    """Построить онтологию OWL из выгрузки базы знаний.

    Соответствие между представлениями:

        категория продуктов   ->  класс OWL (иерархия subClassOf)
        продукт               ->  индивид своего класса категории
        класс блюда           ->  класс OWL (Soup, Salad, MainDish, ...)
        рецепт                ->  индивид класса блюда
        ингредиент            ->  утверждение hasIngredient
        инвентарь             ->  индивид класса Equipment
        диета                 ->  ОПРЕДЕЛЯЕМЫЙ класс с аксиомой эквивалентности

    Последняя строка и есть главное отличие от базы знаний на Prolog:
    там диета - набор фактов о запретах, который используют правила;
    здесь диета - класс, членство в котором вычисляет ризонер.

    Аргумент role_aware выбирает, через какое свойство записывается
    определение диеты:

      False - через hasIngredient, то есть через ВЕСЬ состав блюда.
              Это прямолинейное отображение базы знаний, в котором
              теряется различие между обязательными и необязательными
              ингредиентами;
      True  - через hasRequiredIngredient, охватывающее только
              обязательные ингредиенты и специи.

    Оба варианта построения сохранены намеренно: сравнение их
    результатов с выводом Prolog вынесено в эксперимент, см. main().
    """
    from owlready2 import (
        AllDifferent,
        AllDisjoint,
        DataProperty,
        Not,
        ObjectProperty,
        Thing,
        World,
    )

    # Каждый вариант онтологии строится в СВОЕМ хранилище World.
    # Без этого второй вызов build_ontology получил бы от owlready2
    # ту же онтологию, что и первый (хранилище по умолчанию кеширует
    # онтологии по их IRI), и аксиомы двух вариантов смешались бы.
    storage = world if world is not None else World()
    onto = storage.get_ontology(ONTOLOGY_IRI)

    with onto:

        class FoodItem(Thing):
            """Корневой класс предметной области."""

        class Product(FoodItem):
            """Продукт питания."""

        class Dish(FoodItem):
            """Блюдо, приготавливаемое по рецепту."""

        class Equipment(Thing):
            """Кухонный инвентарь."""

        class hasIngredient(ObjectProperty):
            domain = [Dish]
            range = [Product]

        class requiresEquipment(ObjectProperty):
            domain = [Dish]
            range = [Equipment]

        class hasRequiredIngredient(hasIngredient):
            """Обязательный ингредиент: без него блюдо не готовится.

            Необязательные ингредиенты (сметана к борщу, лимон
            к салату) в это свойство не входят: их можно не класть,
            и на совместимость блюда с диетой они не влияют.
            """

        class hasKeyIngredient(hasRequiredIngredient):
            """Ключевой ингредиент - подсвойство hasRequiredIngredient."""

        class kcalPer100(DataProperty):
            domain = [Product]
            range = [int]

        class shelfLifeDays(DataProperty):
            domain = [Product]
            range = [int]

        class cookingTimeMinutes(DataProperty):
            domain = [Dish]
            range = [int]

        class portionCount(DataProperty):
            domain = [Dish]
            range = [int]

        class difficultyRank(DataProperty):
            domain = [Dish]
            range = [int]

        # --- Классы категорий продуктов ---
        category_classes: dict[str, Any] = {}
        pending = {row["id"]: row for row in source["categories"]}

        # Категории создаются сверху вниз: родительский класс должен
        # существовать до создания потомка. Число проходов ограничено,
        # чтобы некорректная ссылка на несуществующего родителя
        # не привела к зацикливанию.
        for _ in range(12):
            if not pending:
                break
            for category_id, row in list(pending.items()):
                parent_id = row["parent"]
                if parent_id == "root":
                    parent = Product
                elif parent_id in category_classes:
                    parent = category_classes[parent_id]
                else:
                    continue
                new_class = types.new_class(_camel(category_id), (parent,))
                new_class.label = [row["name"]]
                category_classes[category_id] = new_class
                pending.pop(category_id)

        # --- Аксиомы непересекаемости классов ---
        # Без них онтология не дает нужных выводов, и это не
        # оптимизация, а требование корректности.
        #
        # В OWL действует предположение открытого мира, и из того, что
        # картофель объявлен корнеплодом, НЕ следует, что он не
        # относится одновременно к животному белку: такая возможность
        # не запрещена, пока не сказано обратное. Поэтому определение
        # "веганское блюдо не содержит животного белка" не выполняется
        # ни для одного блюда - ризонер не может исключить, что
        # какой-то из его овощей окажется мясом.
        #
        # Побочный эффект столь же важен практически: без явной
        # непересекаемости ризонер перебирает все допустимые варианты
        # отнесения индивидов к классам. На этой онтологии HermiT
        # не завершил классификацию за пять минут, после добавления
        # аксиом справляется за секунды.
        AllDisjoint([Product, Dish, Equipment])

        siblings: dict[str, list[Any]] = {}
        for category_id, row in {r["id"]: r for r in source["categories"]}.items():
            owl_class = category_classes.get(category_id)
            if owl_class is not None:
                siblings.setdefault(row["parent"], []).append(owl_class)
        for group in siblings.values():
            if len(group) > 1:
                AllDisjoint(group)

        # --- Классы блюд по кулинарному классу ---
        dish_classes: dict[str, Any] = {}
        for dish_class in sorted({row["dish_class"] for row in source["recipes"]}):
            new_class = types.new_class(_camel(dish_class) + "Dish", (Dish,))
            new_class.label = [dish_class]
            dish_classes[dish_class] = new_class

        # --- Индивиды: продукты ---
        product_individuals: dict[str, Any] = {}
        for row in source["products"]:
            owl_class = category_classes.get(row["category"], Product)
            individual = owl_class(row["id"])
            individual.label = [row["name"]]
            individual.kcalPer100 = [int(row["kcal"])]
            individual.shelfLifeDays = [int(row["shelf_life"])]
            product_individuals[row["id"]] = individual

        # --- Индивиды: инвентарь ---
        equipment_individuals: dict[str, Any] = {}
        for row in source["equipment"]:
            individual = Equipment(row["id"])
            individual.label = [row["name"]]
            equipment_individuals[row["id"]] = individual

        # --- Индивиды: блюда ---
        dish_individuals: dict[str, Any] = {}
        difficulty_ranks = {"easy": 1, "medium": 2, "advanced": 3}
        for row in source["recipes"]:
            owl_class = dish_classes.get(row["dish_class"], Dish)
            individual = owl_class(row["id"])
            individual.label = [row["name"]]
            individual.cookingTimeMinutes = [int(row["time"])]
            individual.portionCount = [int(row["portions"])]
            individual.difficultyRank = [difficulty_ranks.get(row["difficulty"], 1)]
            dish_individuals[row["id"]] = individual

        AllDifferent(list(dish_individuals.values()))

        for row in source["ingredients"]:
            dish = dish_individuals.get(row["recipe"])
            product = product_individuals.get(row["product"])
            if dish is None or product is None:
                continue
            dish.hasIngredient.append(product)
            if row["role"] != "optional":
                dish.hasRequiredIngredient.append(product)
            if row["role"] == "key":
                dish.hasKeyIngredient.append(product)

        # Индивиды объявляются попарно различными. По умолчанию OWL
        # не считает разные имена разными объектами (нет предположения
        # об уникальности имен), и ризонер был бы вынужден проверять
        # гипотезы вида "говядина и картофель - один и тот же продукт".
        AllDifferent(list(product_individuals.values()))
        AllDifferent(list(equipment_individuals.values()))

        for row in source["recipe_equipment"]:
            dish = dish_individuals.get(row["recipe"])
            equipment = equipment_individuals.get(row["equipment"])
            if dish is not None and equipment is not None:
                dish.requiresEquipment.append(equipment)

        # --- Определяемые классы диет ---
        # Класс диетического блюда задается аксиомой эквивалентности.
        # Это ключевое отличие от базы знаний на Prolog: принадлежность
        # блюда классу здесь не проверяется правилом, а ВЫВОДИТСЯ
        # ризонером из определения класса.
        diet_classes: dict[str, Any] = {}
        diet_property = hasRequiredIngredient if role_aware else hasIngredient
        for row in source["diets"]:
            diet_id = row["id"]
            restrictions = []
            for category_id in row["forbids_categories"]:
                owl_class = category_classes.get(category_id)
                if owl_class is not None:
                    restrictions.append(Not(diet_property.some(owl_class)))
            for product_id in row["forbids_products"]:
                individual = product_individuals.get(product_id)
                if individual is not None:
                    restrictions.append(Not(diet_property.value(individual)))

            if not restrictions:
                # Диета без запретов по составу (например, ограничение
                # только по калорийности) выражается в OWL как класс,
                # совпадающий с классом блюд: численные ограничения
                # на производную величину средствами OWL DL не задаются.
                continue

            new_class = types.new_class(_camel(diet_id) + "Dish", (Dish,))
            new_class.label = [row["name"]]
            expression = Dish
            for restriction in restrictions:
                expression = expression & restriction
            new_class.equivalent_to = [expression]
            diet_classes[diet_id] = new_class

    return onto, {
        "role_aware": role_aware,
        "categories": category_classes,
        "dish_classes": dish_classes,
        "diet_classes": diet_classes,
        "products": product_individuals,
        "dishes": dish_individuals,
        "equipment": equipment_individuals,
    }


def run_reasoner(onto, index: dict[str, Any]) -> dict[str, Any]:
    """Замкнуть мир и запустить DL-ризонер HermiT.

    ЗАМЫКАНИЕ МИРА обязательно. В OWL действует предположение открытого
    мира: из перечисления ингредиентов борща НЕ следует, что других
    ингредиентов у него нет, поэтому ризонер не может заключить, что
    борщ не содержит животного белка, и ни одно блюдо не попадет ни
    в один класс диеты. Вызов close_world добавляет аксиомы, явно
    ограничивающие состав каждого блюда перечисленными ингредиентами,
    и только после этого отрицание в определении класса начинает
    работать так, как ожидается.
    """
    from owlready2 import close_world, sync_reasoner_hermit

    for dish in index["dishes"].values():
        close_world(dish)

    sync_reasoner_hermit([onto], infer_property_values=False, debug=0)

    inferred: dict[str, list[str]] = {}
    for diet_id, diet_class in index["diet_classes"].items():
        inferred[diet_id] = sorted(
            individual.name for individual in diet_class.instances()
        )
    return inferred


def compare_with_prolog(kb: Any, inferred: dict[str, list[str]]) -> dict[str, Any]:
    """Сравнить классификацию ризонера OWL с выводом Prolog.

    Для каждой диеты сравниваются два множества блюд: выведенное
    ризонером HermiT из аксиом онтологии и выведенное Prolog из правил
    базы знаний. Совпадение означает, что обе формализации выражают
    одно и то же знание.

    Сравниваются только диеты, запреты которых выражены через состав.
    Ограничение калорийности (низкокалорийная диета) в OWL DL задать
    нельзя: калорийность порции - величина, вычисляемая из количеств
    ингредиентов, а арифметика такого рода за пределами выразительных
    возможностей языка. Это содержательное ограничение онтологической
    модели, а не недоработка: именно поэтому логическое ядро системы
    построено на Prolog, а онтология играет вспомогательную роль.
    """
    catalog = kb.catalog()
    comparison: dict[str, Any] = {"diets": {}, "agreement": True}

    for diet_row in catalog["diets"]:
        diet_id = diet_row["id"]
        if diet_id not in inferred:
            continue
        prolog_set = set()
        for recipe_row in catalog["recipes"]:
            response = kb.recipe(recipe_row["id"])
            if response.get("ok") and diet_id in response["recipe"]["suitable_diets"]:
                prolog_set.add(recipe_row["id"])
        owl_set = set(inferred[diet_id])

        only_owl = sorted(owl_set - prolog_set)
        only_prolog = sorted(prolog_set - owl_set)
        agree = not only_owl and not only_prolog
        comparison["diets"][diet_id] = {
            "name": diet_row["name"],
            "owl_count": len(owl_set),
            "prolog_count": len(prolog_set),
            "agree": agree,
            "only_owl": only_owl,
            "only_prolog": only_prolog,
        }
        comparison["agreement"] = comparison["agreement"] and agree

    return comparison


def ontology_statistics(onto) -> dict[str, int]:
    """Количественные характеристики построенной онтологии."""
    return {
        "classes": len(list(onto.classes())),
        "object_properties": len(list(onto.object_properties())),
        "data_properties": len(list(onto.data_properties())),
        "individuals": len(list(onto.individuals())),
    }


def classify(source: dict[str, Any], role_aware: bool) -> tuple[Any, dict[str, Any], dict[str, list[str]]]:
    """Построить вариант онтологии и получить классификацию ризонера."""
    onto, index = build_ontology(source, role_aware=role_aware)
    inferred = run_reasoner(onto, index)
    return onto, index, inferred


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

    kb = None
    try:
        from prolog_bridge import KnowledgeBase

        kb = KnowledgeBase()
        source = load_source(kb)
        print("Данные получены из базы знаний на Prolog.")
    except Exception as error:
        print(f"База знаний недоступна ({error}), используется сохраненный срез.")
        source = load_source(None)

    # Prolog-эталон собирается один раз: он не зависит от варианта
    # онтологии и используется для сравнения с обоими.
    results: dict[str, Any] = {}

    variants = [
        ("naive", False, "по всему составу блюда (hasIngredient)"),
        ("role_aware", True, "только по обязательным ингредиентам (hasRequiredIngredient)"),
    ]

    final_onto = None
    for key, role_aware, title in variants:
        print()
        print(f"Вариант онтологии: определения диет {title}")
        onto, index, inferred = classify(source, role_aware)
        statistics = ontology_statistics(onto)
        print(
            f"  классов: {statistics['classes']}, "
            f"объектных свойств: {statistics['object_properties']}, "
            f"свойств-данных: {statistics['data_properties']}, "
            f"индивидов: {statistics['individuals']}"
        )
        for diet_id, dishes in sorted(inferred.items()):
            print(f"    {diet_id:<14}{len(dishes)} блюд")

        if kb is None:
            print("  сравнение с Prolog невозможно: база знаний не подключена")
            continue

        comparison = compare_with_prolog(kb, inferred)
        comparison["ontology_statistics"] = statistics
        comparison["variant"] = key
        comparison["variant_title"] = title
        results[key] = comparison

        header = f"  {'Диета':<22}{'OWL':>6}{'Prolog':>8}{'Совпадение':>13}"
        print(header)
        print("  " + "-" * (len(header) - 2))
        for diet_id, row in comparison["diets"].items():
            verdict = "да" if row["agree"] else "НЕТ"
            print(f"  {row['name']:<22}{row['owl_count']:>6}{row['prolog_count']:>8}{verdict:>13}")
            if row["only_owl"]:
                print(f"      только в OWL:    {', '.join(row['only_owl'])}")
            if row["only_prolog"]:
                print(f"      только в Prolog: {', '.join(row['only_prolog'])}")

        if comparison["agreement"]:
            print("  Обе машины вывода дали одинаковую классификацию.")
        else:
            disagreeing = [
                row["name"] for row in comparison["diets"].values() if not row["agree"]
            ]
            print(f"  Расхождения по диетам: {', '.join(disagreeing)}")

        if role_aware:
            final_onto = onto

    # В файл для Protege сохраняется итоговый, ролеосознанный вариант.
    if final_onto is not None:
        ONTOLOGY_PATH.parent.mkdir(parents=True, exist_ok=True)
        final_onto.save(file=str(ONTOLOGY_PATH), format="rdfxml")
        print()
        print(f"Онтология сохранена: {ONTOLOGY_PATH}")
        print("Файл открывается в редакторе Protege.")

    if results:
        COMPARISON_PATH.write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Результаты сравнения сохранены: {COMPARISON_PATH}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
