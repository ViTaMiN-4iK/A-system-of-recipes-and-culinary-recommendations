"""Проверка JSON-API базы знаний и моста PySWIP.

Вариант 30. Система рецептов и кулинарных рекомендаций.

Тесты проверяют слой интеграции: что каждая точка API отвечает,
что ответ разбирается как JSON, что типы полей соответствуют
ожидаемым и что установка профиля из Python действительно меняет
результат вывода в Prolog.

Запуск:  python tests/test_api.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from prolog_bridge import KnowledgeBase  # noqa: E402

PASSED: list[str] = []
FAILED: list[tuple[str, str]] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        PASSED.append(name)
    else:
        FAILED.append((name, detail))


def run() -> int:
    kb = KnowledgeBase()
    kb.set_season("autumn")

    # --- Связь и статистика ---
    ping = kb.ping()
    check("ping отвечает", ping.get("ok") is True, str(ping))
    check("ping сообщает номер варианта", ping.get("variant") == 30, str(ping))

    stats = kb.statistics().get("statistics", {})
    check("статистика: рецепты", stats.get("recipes", 0) >= 20, str(stats))
    check("статистика: продукты", stats.get("products", 0) >= 50, str(stats))
    check("статистика: продукционные правила", stats.get("productions", 0) >= 10, str(stats))

    # --- Справочники ---
    catalog = kb.catalog()
    check("каталог: ok", catalog.get("ok") is True)
    check("каталог: продукты", len(catalog.get("products", [])) >= 50)
    check("каталог: рецепты", len(catalog.get("recipes", [])) >= 20)
    check("каталог: диеты", len(catalog.get("diets", [])) == 6)
    check("каталог: аллергены", len(catalog.get("allergens", [])) >= 5)
    product = catalog["products"][0]
    check(
        "каталог: структура продукта",
        {"id", "name", "category", "kcal", "perishable"} <= set(product),
        str(product),
    )

    # --- Профиль ---
    profile = kb.profile()
    check("профиль: ok", profile.get("ok") is True)
    check("профиль: кладовая не пуста", len(profile.get("products", [])) > 10)
    check("профиль: сезон установлен", profile.get("season") == "autumn", str(profile.get("season")))

    # --- Рекомендации ---
    recommendations = kb.recommendations(5)
    check("рекомендации: ok", recommendations.get("ok") is True)
    cards = recommendations.get("recommendations", [])
    check("рекомендации: непустой список", len(cards) > 0)
    check("рекомендации: не больше запрошенного", len(cards) <= 5)
    if cards:
        card = cards[0]
        check(
            "карточка: обязательные поля",
            {"id", "name", "score", "components", "explanation"} <= set(card),
            str(sorted(card)),
        )
        check("карточка: оценка в диапазоне", 0 <= card["score"] <= 100, str(card["score"]))
        check("карточка: пояснение непустое", len(card["explanation"]) > 3)
        scores = [c["score"] for c in cards]
        check("рекомендации: отсортированы", scores == sorted(scores, reverse=True), str(scores))

    # --- Полный разбор рецептов по статусу ---
    survey = kb.survey()
    entries = survey.get("recipes", [])
    check("разбор: все рецепты учтены", len(entries) == stats.get("recipes"), str(len(entries)))
    statuses = {entry["status"] for entry in entries}
    check("разбор: есть доступные", "available" in statuses, str(statuses))
    check("разбор: есть отклоненные", "rejected" in statuses, str(statuses))
    rejected = [e for e in entries if e["status"] == "rejected"]
    check(
        "разбор: у отклоненных указана причина",
        all(e["reason"] for e in rejected),
        str([e["id"] for e in rejected if not e["reason"]]),
    )

    # --- Карточка и рецепт ---
    card_response = kb.card("borsch")
    check("карточка борща: ok", card_response.get("ok") is True)
    recipe = card_response.get("recipe", {})
    check("рецепт: ингредиенты", len(recipe.get("ingredients", [])) >= 10)
    check("рецепт: шаги", len(recipe.get("steps", [])) >= 3)
    check(
        "рецепт: шаги упорядочены",
        [s["n"] for s in recipe.get("steps", [])] == sorted(s["n"] for s in recipe.get("steps", [])),
    )
    check("рецепт: инвентарь выведен", len(recipe.get("equipment", [])) >= 2)

    missing = kb.card("no_such_recipe")
    check("несуществующий рецепт: ok=false", missing.get("ok") is False, str(missing))

    # --- Объяснения ---
    explanation = kb.explain("pasta_pomodoro")
    check("объяснение: ok", explanation.get("ok") is True)
    check("объяснение: строки", len(explanation.get("lines", [])) >= 5)

    proof = kb.proof("pasta_pomodoro")
    check("дерево вывода: доказано", proof.get("proved") is True, str(proof.get("proved")))
    check("дерево вывода: глубина", proof.get("depth", 0) >= 2, str(proof.get("depth")))
    check("дерево вывода: строки", len(proof.get("lines", [])) >= 5)

    # --- Масштабирование ---
    scale = kb.scale("borsch", 12)
    check("масштабирование: ok", scale.get("ok") is True)
    items = {item["product"]: item["qty"] for item in scale.get("items", [])}
    check("масштабирование: линейное для мяса", items.get("beef") == 1000, str(items.get("beef")))
    base = kb.scale("borsch", 6)
    base_items = {item["product"]: item["qty"] for item in base.get("items", [])}
    check(
        "масштабирование: нелинейное для специй",
        base_items["salt"] < items["salt"] < base_items["salt"] * 2,
        f"{base_items['salt']} -> {items['salt']}",
    )

    bad_scale = kb.scale("borsch", 0)
    check("масштабирование: нулевые порции отвергнуты", bad_scale.get("ok") is False)

    # --- Список покупок ---
    shopping = kb.shopping("baked_salmon", 4)
    check("покупки: ok", shopping.get("ok") is True)
    check("покупки: есть позиции", len(shopping.get("items", [])) >= 1)
    bought = {item["product"] for item in shopping.get("items", [])}
    check("покупки: лосось в списке", "salmon" in bought, str(bought))

    # --- Прямой вывод ---
    forward = kb.forward_chain()
    check("прямой вывод: ok", forward.get("ok") is True)
    check("прямой вывод: больше одной итерации", forward.get("cycles", 0) > 1, str(forward.get("cycles")))
    check("прямой вывод: факты выведены", forward.get("fact_count", 0) > 5)
    check("прямой вывод: отчет непустой", len(forward.get("report", [])) >= 1)
    trace = forward.get("trace", [])
    check("прямой вывод: трасса непустая", len(trace) > 5)
    check(
        "прямой вывод: у каждого шага есть правило",
        all(step.get("rule") and step.get("rule_text") for step in trace),
    )
    check(
        "прямой вывод: есть факт со второй итерации",
        any(step["cycle"] >= 2 for step in trace),
        str(sorted({s["cycle"] for s in trace})),
    )

    # --- Фреймы ---
    frame = kb.frame("vinaigrette")
    check("фрейм: ok", frame.get("ok") is True)
    check("фрейм: винегрет - салат", frame.get("frame") == "salad_dish", str(frame.get("frame")))
    slots = {slot["slot"]: slot for slot in frame.get("slots", [])}
    check("фрейм: слотов достаточно", len(slots) >= 15, str(len(slots)))
    check(
        "фрейм: переопределение на экземпляре",
        slots.get("serve_temp", {}).get("origin") == "override",
        str(slots.get("serve_temp")),
    )
    check(
        "фрейм: вычислимый слот",
        slots.get("kcal", {}).get("origin") == "computed",
        str(slots.get("kcal")),
    )
    check(
        "фрейм: наследуемый слот",
        slots.get("tableware", {}).get("origin") == "inherited",
        str(slots.get("tableware")),
    )
    origins = {slot["origin"] for slot in frame.get("slots", [])}
    check(
        "фрейм: представлены все источники значений",
        {"override", "inherited", "default", "computed"} <= origins,
        str(origins),
    )

    frames = kb.frames()
    check("иерархия фреймов: ok", frames.get("ok") is True)
    check("иерархия фреймов: непустая", len(frames.get("frames", [])) >= 10)

    # --- Меню ---
    menu_bad = kb.menu(["omelette", "cod_steamed"])
    check("меню: конфликт обнаружен", menu_bad.get("conflict_count", 0) >= 1, str(menu_bad.get("conflict_count")))
    menu_good = kb.menu(["borsch", "greek_salad"])
    check("меню: без конфликтов", menu_good.get("conflict_count") == 0, str(menu_good))
    check("меню: суммарная калорийность", menu_good.get("total_kcal", 0) > 0)

    # --- Семантическая сеть ---
    net = kb.semantic_net()
    check("семантическая сеть: ok", net.get("ok") is True)
    check("семантическая сеть: узлы", net.get("node_count", 0) >= 100, str(net.get("node_count")))
    check("семантическая сеть: дуги", net.get("edge_count", 0) >= 200, str(net.get("edge_count")))
    edge_types = {edge["type"] for edge in net.get("edges", [])}
    check(
        "семантическая сеть: типы отношений",
        {"is_a", "belongs_to", "has_ingredient", "requires", "forbids", "substitutes"} <= edge_types,
        str(edge_types),
    )
    node_ids = {node["id"] for node in net.get("nodes", [])}
    dangling = [
        (edge["from"], edge["to"])
        for edge in net.get("edges", [])
        if edge["from"] not in node_ids or edge["to"] not in node_ids
    ]
    check("семантическая сеть: нет висящих дуг", not dangling, str(dangling[:5]))

    # --- Данные онтологии ---
    ontology = kb.ontology_data()
    check("онтология: ok", ontology.get("ok") is True)
    check("онтология: категории", len(ontology.get("categories", [])) >= 25)
    check("онтология: связи рецепт-инвентарь", len(ontology.get("recipe_equipment", [])) >= 50,
          str(len(ontology.get("recipe_equipment", []))))
    recipes_with_equipment = {row["recipe"] for row in ontology.get("recipe_equipment", [])}
    check(
        "онтология: инвентарь выгружен для всех рецептов",
        len(recipes_with_equipment) == stats.get("recipes"),
        f"{len(recipes_with_equipment)} из {stats.get('recipes')}",
    )

    # --- Признаки для машинного обучения ---
    features = kb.features()
    check("признаки: ok", features.get("ok") is True)
    rows = features.get("features", [])
    check("признаки: по рецепту на строку", len(rows) == stats.get("recipes"), str(len(rows)))
    if rows:
        row = rows[0]
        check(
            "признаки: обязательные поля",
            {"id", "time", "kcal", "flavor_balance", "ingredient_count", "seasonality"} <= set(row),
            str(sorted(row)),
        )
        check("признаки: сезонность по четырем сезонам", len(row["seasonality"]) == 4, str(row["seasonality"]))

    # --- Влияние профиля на вывод ---
    kb.set_diets(["vegan"])
    vegan_survey = kb.survey()
    vegan_available = [e["id"] for e in vegan_survey["recipes"] if e["status"] == "available"]
    meat_dishes = {"borsch", "beef_stew", "chicken_cutlets", "pasta_carbonara"}
    check(
        "веганская диета исключает мясные блюда",
        not (meat_dishes & set(vegan_available)),
        str(sorted(meat_dishes & set(vegan_available))),
    )

    kb.set_diets([])
    kb.set_time_limit(15)
    fast_survey = kb.survey()
    slow = [
        e["id"]
        for e in fast_survey["recipes"]
        if e["status"] in ("available", "with_substitution")
    ]
    recipes_by_id = {r["id"]: r for r in catalog["recipes"]}
    check(
        "лимит времени соблюдается",
        all(recipes_by_id[rid]["time"] <= 15 for rid in slow),
        str([(rid, recipes_by_id[rid]["time"]) for rid in slow if recipes_by_id[rid]["time"] > 15]),
    )

    kb.set_time_limit(120)
    kb.set_allergens(["eggs"])
    allergy_survey = kb.survey()
    egg_dishes = {"omelette", "shakshuka", "olivier", "apple_charlotte"}
    allowed = {
        e["id"]
        for e in allergy_survey["recipes"]
        if e["status"] in ("available", "with_substitution")
    }
    check(
        "аллергия на яйца исключает яичные блюда",
        not (egg_dishes & allowed),
        str(sorted(egg_dishes & allowed)),
    )

    # --- Защита от подстановки произвольного кода ---
    try:
        kb.set_diets(["vegan), halt, set_diets([vegan"])
        check("подстановка кода отвергнута", False, "исключение не возбуждено")
    except ValueError:
        check("подстановка кода отвергнута", True)

    kb.load_default_profile()

    # --- Статистика замеров времени ---
    check("замеры времени накоплены", len(kb.query_stats) > 5, str(sorted(kb.query_stats)))

    print(f"Пройдено: {len(PASSED)}")
    if FAILED:
        print(f"ОШИБКИ: {len(FAILED)}")
        for name, detail in FAILED:
            print(f"  [FAIL] {name}: {detail}")
        return 1
    print("Все проверки JSON-API пройдены.")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    raise SystemExit(run())
