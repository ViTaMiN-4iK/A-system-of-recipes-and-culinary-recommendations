"""Гибридный механизм вывода: логические правила плюс статистическая модель.

Вариант 30. Система рецептов и кулинарных рекомендаций.
Курсовая работа по дисциплине "Языки инженерии знаний".

АРХИТЕКТУРНЫЙ ПРИНЦИП

Две подсистемы отвечают на разные вопросы и объединяются не как
равноправные источники мнений, а иерархически:

  1. ФИЛЬТР (только Prolog). Жесткие ограничения - аллергены, диета,
     наличие ключевых продуктов, инвентарь, лимит времени, уровень
     навыка - проверяются логическими правилами. Блюдо, не прошедшее
     фильтр, исключается БЕЗУСЛОВНО. Никакая оценка модели не способна
     вернуть его в выдачу.

  2. РАНЖИРОВАНИЕ (Prolog и модель вместе). Прошедшие фильтр блюда
     упорядочиваются взвешенной суммой логической оценки (обеспеченность
     продуктами, баланс вкусов, сезонность, время, навык) и вероятности
     положительной оценки, предсказанной моделью.

Почему именно так, а не наоборот. Ошибки двух подсистем имеют разную
цену. Ошибка модели - пользователю предложено блюдо, которое ему не
понравилось: неприятно, но безвредно. Нарушение жесткого ограничения -
блюдо с аллергеном или запрещенным диетой продуктом: последствия
несопоставимы. Поэтому ограничения не входят в взвешенную сумму
слагаемым, которое можно перевесить, а стоят перед ней отдельным
фильтром. Раздел "Эксперимент" ниже измеряет, что происходит, если
этот принцип нарушить.

Формула итоговой оценки:

    hybrid = alpha * prolog_score + (1 - alpha) * 100 * ml_probability

Коэффициент alpha задает доверие к логической составляющей. При
alpha = 1 система превращается в чисто экспертную, при alpha = 0 -
в статистическую с логическим фильтром. Значение по умолчанию 0,6
отдает перевес объяснимой части: рекомендацию, полученную в основном
из правил, система может обосновать пользователю, а вклад модели
обосновать не может.
"""

from __future__ import annotations

import json
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from ml_model import (  # noqa: E402
    MODEL_PATH,
    PreferenceModel,
    SyntheticUser,
    TASTES,
    fetch_recipe_features,
    user_from_profile,
)
from prolog_bridge import KnowledgeBase  # noqa: E402

DEFAULT_ALPHA = 0.6
EXPERIMENT_PATH = PROJECT_ROOT / "data" / "hybrid_experiment.json"


@dataclass
class HybridRecommendation:
    """Одна рекомендация с раскрытием обеих составляющих оценки."""

    recipe_id: str
    name: str
    prolog_score: float
    ml_probability: float
    ml_rating: float
    hybrid_score: float
    explanation: list[str] = field(default_factory=list)
    card: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "recipe_id": self.recipe_id,
            "name": self.name,
            "prolog_score": round(self.prolog_score, 1),
            "ml_probability": round(self.ml_probability, 3),
            "ml_rating": round(self.ml_rating, 2),
            "hybrid_score": round(self.hybrid_score, 1),
            "explanation": self.explanation,
        }


class HybridRecommender:
    """Гибридный механизм вывода над базой знаний и моделью предпочтений."""

    def __init__(
        self,
        kb: KnowledgeBase,
        model: PreferenceModel | None = None,
        alpha: float = DEFAULT_ALPHA,
    ) -> None:
        self.kb = kb
        self.alpha = alpha
        self._recipe_features = {
            row["id"]: row for row in fetch_recipe_features(kb)
        }
        if model is not None:
            self.model = model
        elif MODEL_PATH.is_file():
            self.model = PreferenceModel.load()
        else:
            self.model = None

    # ------------------------------------------------------------------
    @property
    def model_available(self) -> bool:
        return self.model is not None

    def _model_user(self, taste_weights: dict[str, float] | None) -> SyntheticUser:
        """Собрать профиль для модели из текущего профиля базы знаний."""
        profile = self.kb.profile()
        return user_from_profile(profile, taste_weights)

    def _probabilities(
        self,
        recipe_ids: Sequence[str],
        taste_weights: dict[str, float] | None,
    ) -> dict[str, float]:
        """Вероятности положительной оценки для указанных рецептов."""
        if not self.model_available or not recipe_ids:
            # Без модели система работает как чисто экспертная: нейтральная
            # вероятность 0,5 делает статистическое слагаемое постоянным
            # и не меняет порядок, заданный логической оценкой.
            return {recipe_id: 0.5 for recipe_id in recipe_ids}
        recipes = [
            self._recipe_features[recipe_id]
            for recipe_id in recipe_ids
            if recipe_id in self._recipe_features
        ]
        assert self.model is not None
        return self.model.predict_probability(self._model_user(taste_weights), recipes)

    # ------------------------------------------------------------------
    def recommend(
        self,
        limit: int = 5,
        taste_weights: dict[str, float] | None = None,
        alpha: float | None = None,
        with_explanations: bool = True,
    ) -> list[HybridRecommendation]:
        """Построить гибридный рейтинг рекомендаций.

        Шаг 1. Prolog возвращает ТОЛЬКО блюда, прошедшие жесткие
        ограничения, вместе с логической оценкой. Запрашивается
        заведомо больше рецептов, чем нужно: после пересортировки
        с учетом модели верхние позиции могут измениться, и обрезать
        список до limit нужно уже ПОСЛЕ смешивания оценок.
        """
        weight = self.alpha if alpha is None else alpha
        response = self.kb.recommendations(max(limit * 4, 20))
        cards = response.get("recommendations", [])
        if not cards:
            return []

        recipe_ids = [card["id"] for card in cards]
        probabilities = self._probabilities(recipe_ids, taste_weights)

        recommendations: list[HybridRecommendation] = []
        for card in cards:
            prolog_score = float(card["score"])
            probability = float(probabilities.get(card["id"], 0.5))
            hybrid = weight * prolog_score + (1.0 - weight) * 100.0 * probability
            recommendations.append(
                HybridRecommendation(
                    recipe_id=card["id"],
                    name=card["name"],
                    prolog_score=prolog_score,
                    ml_probability=probability,
                    ml_rating=1.0 + 4.0 * probability,
                    hybrid_score=hybrid,
                    explanation=self._explain(card, prolog_score, probability, hybrid, weight)
                    if with_explanations
                    else [],
                    card=card,
                )
            )

        recommendations.sort(key=lambda item: item.hybrid_score, reverse=True)
        return recommendations[:limit]

    def _explain(
        self,
        card: dict[str, Any],
        prolog_score: float,
        probability: float,
        hybrid: float,
        weight: float,
    ) -> list[str]:
        """Объяснение гибридной оценки.

        К объяснению логической части, которое формирует Prolog,
        добавляется расшифровка вклада модели. Честность объяснения
        здесь существенна: вклад модели нельзя обосновать так же, как
        правило, поэтому он и называется оценкой схожести с прежними
        предпочтениями, а не причиной.
        """
        lines = list(card.get("explanation", []))
        lines.append(
            f"Логическая оценка {prolog_score:.1f} из 100 получена из правил базы знаний "
            f"и полностью объяснима перечисленными выше причинами."
        )
        if self.model_available:
            lines.append(
                f"Модель предпочтений оценивает вероятность положительной оценки "
                f"в {probability:.2f}, что соответствует примерно "
                f"{1.0 + 4.0 * probability:.1f} балла из 5. Эта часть оценки получена "
                f"статистически, по схожести блюда с теми, что нравились ранее, "
                f"и отдельного логического обоснования не имеет."
            )
        else:
            lines.append(
                "Модель предпочтений не загружена, поэтому итоговая оценка "
                "определяется только правилами базы знаний."
            )
        lines.append(
            f"Итоговая гибридная оценка {hybrid:.1f} = "
            f"{weight:.2f} x {prolog_score:.1f} + {1.0 - weight:.2f} x 100 x {probability:.2f}."
        )
        return lines

    # ------------------------------------------------------------------
    def ml_only_ranking(
        self,
        limit: int = 5,
        taste_weights: dict[str, float] | None = None,
    ) -> list[dict[str, Any]]:
        """Рейтинг ТОЛЬКО по модели, без логического фильтра.

        Метод нужен исключительно для эксперимента: он показывает,
        что происходит, если отказаться от проверки жестких ограничений
        и довериться статистике. В рабочем режиме системы он не
        используется.
        """
        recipes = list(self._recipe_features.values())
        probabilities = self._probabilities([row["id"] for row in recipes], taste_weights)
        ranked = sorted(
            recipes, key=lambda row: probabilities.get(row["id"], 0.0), reverse=True
        )
        return [
            {
                "recipe_id": row["id"],
                "name": row["name"],
                "ml_probability": probabilities.get(row["id"], 0.0),
            }
            for row in ranked[:limit]
        ]


# =====================================================================
# ЭКСПЕРИМЕНТ: сравнение трех стратегий рекомендации
# =====================================================================

def _random_scenario(
    rng: random.Random,
    catalog: dict[str, Any],
    recipe_ingredients: dict[str, list[str]],
) -> dict[str, Any]:
    """Случайный сценарий: кладовая, ограничения и предпочтения.

    Кладовая собирается НЕ как случайное подмножество продуктов, а
    вокруг нескольких случайно выбранных рецептов: берутся все их
    обязательные ингредиенты, к которым добавляются случайные
    посторонние продукты.

    Первый вариант генератора набирал кладовую случайно, и это
    обесценивало эксперимент. Замер: при случайной кладовой из 12-30
    продуктов из 69 выдача была пустой в 35 сценариях из 40, при
    кладовой из 30-55 продуктов выполнимых рецептов оказывалось
    в среднем 1,9. Причина в том, что рецепт требует ВСЕ свои
    ключевые ингредиенты одновременно: вероятность случайно собрать
    полный комплект хотя бы для одного рецепта низка, и эксперимент
    измерял редкость такого совпадения, а не качество стратегий.

    Сборка кладовой вокруг рецептов воспроизводит поведение человека,
    который покупает продукты под задуманные блюда, и дает сценарии,
    в которых есть из чего выбирать.
    """
    products = [row["id"] for row in catalog.get("products", [])]
    equipment = [row["id"] for row in catalog.get("equipment", [])]
    diets = [row["id"] for row in catalog.get("diets", [])]
    allergens = [row["id"] for row in catalog.get("allergens", [])]
    recipe_ids = list(recipe_ingredients)

    planned = rng.sample(recipe_ids, rng.randint(4, 7))
    pantry: set[str] = set()
    for recipe_id in planned:
        pantry.update(recipe_ingredients[recipe_id])

    # Посторонние продукты: человек держит в запасе не только то,
    # что нужно для задуманных блюд.
    extras = [product for product in products if product not in pantry]
    if extras:
        pantry.update(rng.sample(extras, min(len(extras), rng.randint(3, 10))))

    # Часть продуктов из плана могла закончиться: это и дает работу
    # механизму замен и списку покупок.
    consumed = rng.sample(sorted(pantry), min(len(pantry), rng.randint(0, 4)))
    for product in consumed:
        if product not in ("salt", "water", "pepper_black"):
            pantry.discard(product)

    chosen_equipment = rng.sample(equipment, rng.randint(7, len(equipment)))
    chosen_diets = rng.sample(diets, rng.choice([0, 0, 0, 1, 1]))
    chosen_allergens = rng.sample(allergens, rng.choice([0, 0, 0, 1]))

    return {
        "planned_recipes": planned,
        "pantry": {product: None for product in sorted(pantry)},
        "equipment": chosen_equipment,
        "diets": chosen_diets,
        "allergens": chosen_allergens,
        "skill": rng.choice(["novice", "amateur", "advanced"]),
        "time_limit": rng.choice([30, 45, 60, 90, 120]),
        "portions": rng.choice([1, 2, 4, 6]),
        "season": rng.choice(["spring", "summer", "autumn", "winter"]),
        "taste_weights": {taste: rng.uniform(-1.0, 1.0) for taste in TASTES},
    }


def _recipe_ingredient_map(catalog: dict[str, Any], kb: KnowledgeBase) -> dict[str, list[str]]:
    """Обязательные ингредиенты каждого рецепта - основа сборки кладовой."""
    mapping: dict[str, list[str]] = {}
    for row in catalog.get("recipes", []):
        response = kb.recipe(row["id"])
        if not response.get("ok"):
            continue
        mapping[row["id"]] = [
            item["product"]
            for item in response["recipe"]["ingredients"]
            if item["role"] != "optional"
        ]
    return mapping


def _violations(kb: KnowledgeBase, recipe_ids: Iterable[str]) -> list[dict[str, Any]]:
    """Какие из предложенных блюд нарушают жесткие ограничения.

    Проверка выполняется тем же логическим ядром, что и фильтр: это
    и есть смысл эксперимента - показать, что статистическая модель
    не соблюдает ограничения, которые правила проверяют точно.
    """
    found: list[dict[str, Any]] = []
    for recipe_id in recipe_ids:
        response = kb.rejection(recipe_id)
        reasons = response.get("reasons", [])
        if reasons:
            found.append(
                {
                    "recipe_id": recipe_id,
                    "reasons": [row["text"] for row in reasons],
                    "kinds": sorted({row["term"].split("(")[0] for row in reasons}),
                }
            )
    return found


def run_experiment(
    scenarios: int = 60,
    limit: int = 5,
    alphas: Sequence[float] = (0.0, 0.25, 0.5, 0.75, 1.0),
    alpha_limit: int = 3,
    seed: int = 2026,
) -> dict[str, Any]:
    """Сравнить три стратегии рекомендации на случайных сценариях.

    Стратегии:
      logic   - только логический вывод (чистая экспертная система);
      ml      - только модель предпочтений, без логического фильтра;
      hybrid  - логический фильтр плюс смешанное ранжирование.

    Измеряются два показателя, находящиеся в конфликте:
      - число нарушений жестких ограничений в выдаче (чем меньше, тем лучше);
      - средняя предсказанная оценка выданных блюд (чем больше, тем лучше).
    """
    rng = random.Random(seed)
    kb = KnowledgeBase()
    catalog = kb.catalog()
    recipe_ingredients = _recipe_ingredient_map(catalog, kb)
    recommender = HybridRecommender(kb)

    summary: dict[str, Any] = {
        "scenarios": scenarios,
        "limit": limit,
        "model_available": recommender.model_available,
        "strategies": {},
        "alpha_sweep": [],
        "timing": {},
        "empty_outputs": {},
    }

    feasible_counts: list[int] = []
    candidate_counts: list[int] = []

    strategies = ("logic", "ml", "hybrid")
    totals = {
        name: {
            "violations": 0,
            "violating_items": 0,
            "items": 0,
            "rating_sum": 0.0,
            "empty": 0,
        }
        for name in strategies
    }
    violation_kinds: dict[str, dict[str, int]] = {name: {} for name in strategies}
    elapsed = {name: 0.0 for name in strategies}

    # Влияние коэффициента alpha измеряется ТОЛЬКО на сценариях, где
    # выполнимых рецептов больше, чем запрошено к выдаче. Коэффициент
    # задает порядок ранжирования, и если выполнимых блюд меньше
    # запрошенного числа, выдача совпадает при любом его значении -
    # такие сценарии в среднее вносят только шум и маскируют эффект.
    # Для этой части эксперимента запрашивается меньше блюд
    # (alpha_limit), чтобы подходящих сценариев было больше.
    alpha_totals = {
        alpha: {
            "items": 0,
            "rating_sum": 0.0,
            "prolog_sum": 0.0,
            "violating_items": 0,
            "scenarios": 0,
        }
        for alpha in alphas
    }

    for _ in range(scenarios):
        scenario = _random_scenario(rng, catalog, recipe_ingredients)
        kb.apply_profile(
            pantry=scenario["pantry"],
            equipment=scenario["equipment"],
            diets=scenario["diets"],
            allergens=scenario["allergens"],
            skill=scenario["skill"],
            time_limit=scenario["time_limit"],
            portions=scenario["portions"],
            season=scenario["season"],
        )
        weights = scenario["taste_weights"]

        # Сколько рецептов вообще прошло жесткие ограничения в этом
        # сценарии. Показатель характеризует сами сценарии, а не
        # стратегии, и нужен для оценки информативности эксперимента:
        # если выполнимых рецептов меньше запрошенного числа, порядок
        # ранжирования ничего не меняет, и сравнение стратегий по
        # привлекательности выдачи теряет смысл.
        survey = kb.survey()
        feasible = [
            row["id"]
            for row in survey.get("recipes", [])
            if row["status"] in ("available", "with_substitution")
        ]
        feasible_counts.append(len(feasible))

        # --- Стратегия logic: чистый логический вывод ---
        started = time.perf_counter()
        logic_items = recommender.recommend(limit, weights, alpha=1.0)
        elapsed["logic"] += time.perf_counter() - started

        # --- Стратегия ml: только модель, без логического фильтра ---
        started = time.perf_counter()
        ml_items = recommender.ml_only_ranking(limit, weights)
        elapsed["ml"] += time.perf_counter() - started

        # --- Стратегия hybrid ---
        started = time.perf_counter()
        hybrid_items = recommender.recommend(limit, weights, alpha=DEFAULT_ALPHA)
        elapsed["hybrid"] += time.perf_counter() - started

        outputs = {
            "logic": [item.recipe_id for item in logic_items],
            "ml": [item["recipe_id"] for item in ml_items],
            "hybrid": [item.recipe_id for item in hybrid_items],
        }
        ratings = {
            "logic": [item.ml_rating for item in logic_items],
            "ml": [1.0 + 4.0 * item["ml_probability"] for item in ml_items],
            "hybrid": [item.ml_rating for item in hybrid_items],
        }

        for name in strategies:
            ids = outputs[name]
            totals[name]["items"] += len(ids)
            totals[name]["rating_sum"] += sum(ratings[name])
            if not ids:
                totals[name]["empty"] += 1
            bad = _violations(kb, ids)
            if bad:
                totals[name]["violations"] += 1
                totals[name]["violating_items"] += len(bad)
                for entry in bad:
                    for kind in entry["kinds"]:
                        violation_kinds[name][kind] = violation_kinds[name].get(kind, 0) + 1

        # --- Влияние коэффициента alpha ---
        candidate_counts.append(len(feasible))
        if len(feasible) > alpha_limit:
            for alpha in alphas:
                items = recommender.recommend(
                    alpha_limit, weights, alpha=alpha, with_explanations=False
                )
                alpha_totals[alpha]["scenarios"] += 1
                alpha_totals[alpha]["items"] += len(items)
                alpha_totals[alpha]["rating_sum"] += sum(item.ml_rating for item in items)
                alpha_totals[alpha]["prolog_sum"] += sum(item.prolog_score for item in items)
                bad = _violations(kb, [item.recipe_id for item in items])
                alpha_totals[alpha]["violating_items"] += len(bad)

    for name in strategies:
        data = totals[name]
        items = data["items"] or 1
        summary["strategies"][name] = {
            "scenarios_with_violations": data["violations"],
            "violation_rate": data["violations"] / scenarios,
            "violating_items": data["violating_items"],
            "violating_item_share": data["violating_items"] / items,
            "mean_predicted_rating": data["rating_sum"] / items,
            "items_returned": data["items"],
            "empty_outputs": data["empty"],
            "violation_kinds": dict(
                sorted(violation_kinds[name].items(), key=lambda kv: -kv[1])
            ),
            "mean_seconds_per_scenario": elapsed[name] / scenarios,
        }

    for alpha in alphas:
        data = alpha_totals[alpha]
        items = data["items"] or 1
        summary["alpha_sweep"].append(
            {
                "alpha": alpha,
                "mean_predicted_rating": data["rating_sum"] / items,
                "mean_prolog_score": data["prolog_sum"] / items,
                "violating_items": data["violating_items"],
                "scenarios": data["scenarios"],
            }
        )
    summary["alpha_sweep_limit"] = alpha_limit

    informative = [count for count in feasible_counts if count > alpha_limit]
    summary["scenario_profile"] = {
        "mean_feasible_recipes": sum(feasible_counts) / max(len(feasible_counts), 1),
        "max_feasible_recipes": max(feasible_counts) if feasible_counts else 0,
        "min_feasible_recipes": min(feasible_counts) if feasible_counts else 0,
        "scenarios_with_choice": len(informative),
        "scenarios_total": scenarios,
    }

    summary["timing"] = {
        name: round(elapsed[name] / scenarios * 1000.0, 2) for name in strategies
    }
    summary["query_stats"] = {
        name: {
            "calls": stat.calls,
            "mean_ms": round(stat.mean_ms, 3),
            "min_ms": round(stat.min_ms, 3),
            "max_ms": round(stat.max_ms, 3),
        }
        for name, stat in sorted(kb.query_stats.items())
    }

    kb.load_default_profile()
    return summary


def plot_experiment(summary: dict[str, Any]) -> list[Path]:
    """Графики по результатам эксперимента."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    images_dir = PROJECT_ROOT / "docs" / "img"
    images_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    labels = {
        "logic": "Только правила",
        "ml": "Только модель",
        "hybrid": "Гибридный вывод",
    }
    names = [labels[key] for key in ("logic", "ml", "hybrid")]
    violations = [
        summary["strategies"][key]["violating_item_share"] * 100
        for key in ("logic", "ml", "hybrid")
    ]
    ratings = [
        summary["strategies"][key]["mean_predicted_rating"]
        for key in ("logic", "ml", "hybrid")
    ]

    figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    bars = axes[0].bar(names, violations, color=["#4a7ebb", "#c0504d", "#9bbb59"])
    axes[0].set_ylabel("Доля выдач с нарушением, процент")
    axes[0].set_title("Нарушения жестких ограничений")
    axes[0].grid(axis="y", alpha=0.3)
    for bar, value in zip(bars, violations):
        axes[0].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.5,
            f"{value:.1f}",
            ha="center",
        )

    bars = axes[1].bar(names, ratings, color=["#4a7ebb", "#c0504d", "#9bbb59"])
    axes[1].set_ylabel("Средняя предсказанная оценка, баллы из 5")
    axes[1].set_ylim(1, 5)
    axes[1].set_title("Предсказанная привлекательность выдачи")
    axes[1].grid(axis="y", alpha=0.3)
    for bar, value in zip(bars, ratings):
        axes[1].text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 0.05,
            f"{value:.2f}",
            ha="center",
        )

    figure.suptitle("Сравнение стратегий рекомендации")
    figure.tight_layout()
    path = images_dir / "hybrid_strategies.png"
    figure.savefig(path, dpi=150)
    plt.close(figure)
    created.append(path)

    # --- Влияние коэффициента alpha ---
    sweep = summary.get("alpha_sweep", [])
    if sweep:
        alphas = [row["alpha"] for row in sweep]
        rating = [row["mean_predicted_rating"] for row in sweep]
        prolog = [row["mean_prolog_score"] for row in sweep]

        figure, axis_left = plt.subplots(figsize=(8, 4.5))
        axis_left.plot(alphas, rating, "o-", color="#c0504d", label="Предсказанная оценка, баллы")
        axis_left.set_xlabel("Коэффициент alpha (доверие логической составляющей)")
        axis_left.set_ylabel("Предсказанная оценка, баллы из 5", color="#c0504d")
        axis_left.tick_params(axis="y", labelcolor="#c0504d")
        axis_left.grid(alpha=0.3)

        axis_right = axis_left.twinx()
        axis_right.plot(alphas, prolog, "s--", color="#4a7ebb", label="Логическая оценка")
        axis_right.set_ylabel("Логическая оценка, из 100", color="#4a7ebb")
        axis_right.tick_params(axis="y", labelcolor="#4a7ebb")

        axis_left.set_title("Баланс между объяснимостью и предсказанной привлекательностью")
        figure.tight_layout()
        path = images_dir / "hybrid_alpha_sweep.png"
        figure.savefig(path, dpi=150)
        plt.close(figure)
        created.append(path)

    return created


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print("Эксперимент: сравнение стратегий рекомендации")
    print("Генерация случайных сценариев и прогон трех стратегий...")
    summary = run_experiment()

    print()
    header = f"{'Стратегия':<20}{'Нарушений, %':>14}{'Сценариев с нарушением':>24}{'Оценка, баллы':>15}{'Время, мс':>11}"
    print(header)
    print("-" * len(header))
    titles = {"logic": "Только правила", "ml": "Только модель", "hybrid": "Гибридный вывод"}
    for key in ("logic", "ml", "hybrid"):
        row = summary["strategies"][key]
        print(
            f"{titles[key]:<20}"
            f"{row['violating_item_share'] * 100:>14.1f}"
            f"{row['scenarios_with_violations']:>24}"
            f"{row['mean_predicted_rating']:>15.2f}"
            f"{summary['timing'][key]:>11.1f}"
        )

    profile = summary["scenario_profile"]
    print()
    print(
        f"Сценарии: выполнимых рецептов в среднем {profile['mean_feasible_recipes']:.1f} "
        f"(от {profile['min_feasible_recipes']} до {profile['max_feasible_recipes']}); "
        f"выбор из более чем {summary['alpha_sweep_limit']} блюд был в "
        f"{profile['scenarios_with_choice']} сценариях из {profile['scenarios_total']}."
    )

    print()
    print("Виды нарушений у стратегии без логического фильтра:")
    kinds = summary["strategies"]["ml"]["violation_kinds"]
    if kinds:
        for kind, count in kinds.items():
            print(f"  {kind:<16}{count}")
    else:
        print("  нарушений не обнаружено")

    print()
    sweep = summary["alpha_sweep"]
    print(
        f"Влияние коэффициента alpha (выдача по {summary['alpha_sweep_limit']} блюда, "
        f"только сценарии с реальным выбором: {sweep[0]['scenarios'] if sweep else 0}):"
    )
    print(f"{'alpha':>7}{'Оценка модели':>16}{'Логическая оценка':>20}{'Нарушений':>12}")
    for row in sweep:
        print(
            f"{row['alpha']:>7.2f}{row['mean_predicted_rating']:>16.3f}"
            f"{row['mean_prolog_score']:>20.2f}{row['violating_items']:>12}"
        )

    EXPERIMENT_PATH.parent.mkdir(parents=True, exist_ok=True)
    EXPERIMENT_PATH.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print()
    print(f"Результаты сохранены: {EXPERIMENT_PATH}")

    try:
        for path in plot_experiment(summary):
            print(f"График сохранен:      {path}")
    except Exception as error:
        print(f"Графики не построены: {error}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
