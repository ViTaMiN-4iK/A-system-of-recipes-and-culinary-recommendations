"""Модуль машинного обучения: предсказание пользовательской оценки блюда.

Вариант 30. Система рецептов и кулинарных рекомендаций.
Курсовая работа по дисциплине "Языки инженерии знаний".

ЗАЧЕМ В ЭКСПЕРТНОЙ СИСТЕМЕ НУЖНА СТАТИСТИЧЕСКАЯ МОДЕЛЬ

Логическое ядро на Prolog отвечает на вопрос, который имеет точный
ответ: можно ли приготовить блюдо из имеющихся продуктов, не нарушив
диету, аллергические ограничения, лимит времени и доступный инвентарь.
Эти знания формализуемы правилами, потому что они объективны.

Но у рекомендации есть и вторая сторона - ПОНРАВИТСЯ ли блюдо именно
этому пользователю. Такое знание правилами не выражается: оно
индивидуально, меняется со временем и не имеет формулировки, которую
эксперт мог бы продиктовать. Зато оно наблюдаемо: если известны оценки,
которые пользователь ставил блюдам раньше, зависимость можно восстановить
статистически.

Отсюда разделение ролей в гибридной системе:
  - Prolog решает, ДОПУСТИМО ли блюдо (жесткие ограничения);
  - модель машинного обучения оценивает, насколько блюдо ПОНРАВИТСЯ;
  - итоговый рейтинг строится из обеих оценок (см. src/hybrid.py).

ОТКУДА БЕРУТСЯ ДАННЫЕ

Реальной истории оценок у учебной системы нет, поэтому обучающая
выборка генерируется. Генерация устроена так, чтобы задача была
содержательной, а не вырожденной: оценка порождается скрытой функцией
предпочтений с нелинейностями и шумом. Модель этой функции не видит -
она получает только признаки и оценки, как получала бы их от реальных
пользователей.

Важная оговорка, которую нужно держать в уме при чтении метрик:
качество модели на синтетических данных характеризует способность
алгоритма восстановить ИМЕННО ЭТУ заложенную зависимость, а не
точность предсказания реальных вкусов. На реальных данных метрики
будут ниже. Синтетика позволяет проверить работоспособность
конвейера обучения и механизма гибридного вывода, но не заменяет
проверку на реальной истории оценок.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
MODEL_PATH = DATA_DIR / "preference_model.joblib"
DATASET_PATH = DATA_DIR / "ratings.csv"
METRICS_PATH = DATA_DIR / "ml_metrics.json"
FEATURES_PATH = DATA_DIR / "recipe_features.json"

TASTES = ("sweet", "sour", "salty", "bitter", "umami", "spicy")
SEASONS = ("spring", "summer", "autumn", "winter")
DISH_CLASSES = ("soup", "salad", "main", "side", "breakfast", "baking", "drink")
SKILL_RANKS = {"novice": 1, "amateur": 2, "advanced": 3}

# Порог, выше которого оценка считается положительной. Пять баллов
# превращаются в бинарную задачу "понравится или нет": именно такой
# ответ нужен механизму гибридного вывода, а дробная оценка от 1 до 5
# все равно не имеет для пользователя операционного смысла.
LIKED_THRESHOLD = 4

RANDOM_SEED = 42


# =====================================================================
# Признаки рецептов из базы знаний
# =====================================================================


def fetch_recipe_features(kb: Any | None = None) -> list[dict[str, Any]]:
    """Получить признаки рецептов из базы знаний на Prolog.

    Если база знаний недоступна, используется ранее сохраненный срез
    из data/recipe_features.json: обучение модели не должно требовать
    запущенного Prolog, иначе эксперименты нельзя воспроизвести
    отдельно от остальной системы.
    """
    if kb is not None:
        response = kb.features()
        if response.get("ok"):
            rows = response["features"]
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            FEATURES_PATH.write_text(
                json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            return rows

    if FEATURES_PATH.is_file():
        return json.loads(FEATURES_PATH.read_text(encoding="utf-8"))

    raise RuntimeError(
        "Признаки рецептов недоступны: база знаний не подключена, "
        f"а срез {FEATURES_PATH} не найден. Запустите с подключенной базой знаний."
    )


# =====================================================================
# Генерация обучающей выборки
# =====================================================================


@dataclass
class SyntheticUser:
    """Профиль вкусов виртуального пользователя.

    Пользователь описывается весами по шести базовым вкусам, целевой
    калорийностью порции, уровнем навыка, лимитом времени и
    предпочитаемым классом блюд.
    """

    taste_weights: dict[str, float]
    target_kcal: float
    skill_rank: int
    time_limit: int
    favourite_class: str
    hurry: int
    season: str


def _random_user(rng: np.random.Generator) -> SyntheticUser:
    weights = {taste: float(rng.uniform(-1.0, 1.0)) for taste in TASTES}
    return SyntheticUser(
        taste_weights=weights,
        target_kcal=float(rng.uniform(200, 600)),
        skill_rank=int(rng.integers(1, 4)),
        time_limit=int(rng.choice([15, 20, 30, 45, 60, 90, 120])),
        favourite_class=str(rng.choice(DISH_CLASSES)),
        hurry=int(rng.integers(0, 2)),
        season=str(rng.choice(SEASONS)),
    )


def _latent_preference(user: SyntheticUser, recipe: dict[str, Any]) -> float:
    """Скрытая функция предпочтений, которую модель должна восстановить.

    Функция намеренно нелинейна: в ней есть пороговые эффекты
    (спешка, превышение лимита времени), взаимодействие признаков
    (навык и сложность) и насыщение (отклонение калорийности). На
    линейно разделимых данных сравнение алгоритмов не имело бы смысла -
    логистическая регрессия показала бы то же, что и ансамбли, и
    выбор модели нечем было бы обосновать.
    """
    score = 0.0

    # Вкусовые предпочтения: скалярное произведение весов пользователя
    # и нормированного вкусового профиля блюда.
    tastes = recipe.get("tastes", {})
    total_intensity = sum(float(v) for v in tastes.values()) or 1.0
    for taste in TASTES:
        share = float(tastes.get(taste, 0)) / total_intensity
        score += 2.5 * user.taste_weights[taste] * share

    # Баланс вкусов нравится всем, но в разной степени.
    score += 1.2 * float(recipe.get("flavor_balance", 0.0))

    # Сезонность в сезоне пользователя.
    seasonality = recipe.get("seasonality", {})
    score += 1.0 * float(seasonality.get(user.season, 0.0))

    # Отклонение калорийности от целевой: эффект насыщается, то есть
    # разница между 300 и 600 ккал важна, а между 900 и 1200 почти нет.
    kcal_gap = abs(float(recipe.get("kcal", 0)) - user.target_kcal)
    score -= 1.5 * (kcal_gap / (kcal_gap + 250.0))

    # Пороговый эффект: превышение лимита времени резко снижает оценку,
    # а в режиме спешки штраф еще жестче.
    time_value = float(recipe.get("time", 0))
    if time_value > user.time_limit:
        score -= 1.5 + 1.5 * user.hurry
    else:
        score += 0.6 * (1.0 - time_value / max(user.time_limit, 1))

    # Взаимодействие навыка и сложности: начинающий не любит сложное,
    # опытный скучает на простом.
    difficulty = int(recipe.get("difficulty_rank", 1))
    gap = user.skill_rank - difficulty
    if gap < 0:
        score -= 1.2 * abs(gap)
    else:
        score -= 0.3 * gap

    # Предпочитаемый класс блюд.
    if recipe.get("dish_class") == user.favourite_class:
        score += 1.0

    # Много ингредиентов и шагов утомляет.
    score -= 0.05 * max(0, int(recipe.get("ingredient_count", 0)) - 8)
    score -= 0.06 * max(0, int(recipe.get("step_count", 0)) - 3)

    return score


def generate_dataset(
    recipes: list[dict[str, Any]],
    users: int = 400,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """Сгенерировать выборку оценок: каждый пользователь оценивает все рецепты."""
    rng = np.random.default_rng(seed)
    rows: list[dict[str, Any]] = []

    for user_id in range(users):
        user = _random_user(rng)
        for recipe in recipes:
            latent = _latent_preference(user, recipe)
            # Шум наблюдения: пользователь не всегда последователен.
            noisy = latent + float(rng.normal(0.0, 0.8))
            rating = int(np.clip(round(3.0 + noisy), 1, 5))
            rows.append(
                _build_row(user_id, user, recipe, rating)
            )

    frame = pd.DataFrame(rows)
    frame["liked"] = (frame["rating"] >= LIKED_THRESHOLD).astype(int)
    return frame


def _build_row(
    user_id: int,
    user: SyntheticUser,
    recipe: dict[str, Any],
    rating: int | None = None,
) -> dict[str, Any]:
    """Собрать одну строку выборки: признаки пользователя и рецепта."""
    tastes = recipe.get("tastes", {})
    total_intensity = sum(float(v) for v in tastes.values()) or 1.0
    seasonality = recipe.get("seasonality", {})

    row: dict[str, Any] = {
        "user_id": user_id,
        "recipe_id": recipe.get("id"),
        # --- Признаки пользователя ---
        "user_skill_rank": user.skill_rank,
        "user_time_limit": user.time_limit,
        "user_target_kcal": user.target_kcal,
        "user_hurry": user.hurry,
        # --- Признаки рецепта ---
        "recipe_time": float(recipe.get("time", 0)),
        "recipe_difficulty": int(recipe.get("difficulty_rank", 1)),
        "recipe_portions": int(recipe.get("portions", 1)),
        "recipe_kcal": float(recipe.get("kcal", 0)),
        "recipe_flavor_balance": float(recipe.get("flavor_balance", 0.0)),
        "recipe_ingredients": int(recipe.get("ingredient_count", 0)),
        "recipe_key_ingredients": int(recipe.get("key_ingredient_count", 0)),
        "recipe_steps": int(recipe.get("step_count", 0)),
        "recipe_equipment": int(recipe.get("equipment_count", 0)),
        # --- Производные признаки ---
        "time_over_limit": float(max(0.0, float(recipe.get("time", 0)) - user.time_limit)),
        "kcal_gap": abs(float(recipe.get("kcal", 0)) - user.target_kcal),
        "skill_gap": user.skill_rank - int(recipe.get("difficulty_rank", 1)),
        "seasonality_now": float(seasonality.get(user.season, 0.0)),
        "is_favourite_class": int(recipe.get("dish_class") == user.favourite_class),
    }

    for taste in TASTES:
        row[f"user_pref_{taste}"] = user.taste_weights[taste]
        row[f"recipe_taste_{taste}"] = float(tastes.get(taste, 0)) / total_intensity

    for dish_class in DISH_CLASSES:
        row[f"class_{dish_class}"] = int(recipe.get("dish_class") == dish_class)

    for season in SEASONS:
        row[f"season_{season}"] = int(user.season == season)

    if rating is not None:
        row["rating"] = rating
    return row


def feature_columns(frame: pd.DataFrame) -> list[str]:
    """Признаки для обучения: без идентификаторов и без целевых полей."""
    excluded = {"user_id", "recipe_id", "rating", "liked"}
    return [column for column in frame.columns if column not in excluded]


# =====================================================================
# Обучение и сравнение моделей
# =====================================================================


def build_candidates() -> dict[str, Any]:
    """Набор моделей-кандидатов для сравнения.

    Логистическая регрессия включена как базовая линия: если ансамбли
    не превосходят ее, усложнение модели не оправдано. Решающее дерево
    интересно интерпретируемостью, случайный лес и градиентный бустинг -
    качеством на нелинейных зависимостях.
    """
    return {
        "Логистическая регрессия": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "model",
                    LogisticRegression(max_iter=2000, random_state=RANDOM_SEED),
                ),
            ]
        ),
        "Решающее дерево": DecisionTreeClassifier(
            max_depth=8, min_samples_leaf=20, random_state=RANDOM_SEED
        ),
        "Случайный лес": RandomForestClassifier(
            n_estimators=200,
            max_depth=14,
            min_samples_leaf=5,
            n_jobs=-1,
            random_state=RANDOM_SEED,
        ),
        "Градиентный бустинг": GradientBoostingClassifier(
            n_estimators=150, max_depth=3, random_state=RANDOM_SEED
        ),
    }


@dataclass
class ModelMetrics:
    """Метрики качества одной модели."""

    name: str
    accuracy: float
    precision: float
    recall: float
    f1: float
    roc_auc: float
    cv_f1_mean: float
    cv_f1_std: float
    mae_rating: float
    fit_seconds: float


def train_and_compare(
    frame: pd.DataFrame,
    test_size: float = 0.25,
    seed: int = RANDOM_SEED,
) -> tuple[dict[str, ModelMetrics], Any, dict[str, Any]]:
    """Обучить кандидатов, сравнить метрики, вернуть лучшую модель.

    Разбиение выполняется ПО ПОЛЬЗОВАТЕЛЯМ, а не по строкам. Случайное
    разбиение по строкам оставило бы оценки одного и того же
    пользователя и в обучении, и в контроле, и модель могла бы
    опираться на запомненные предпочтения конкретного человека.
    Метрики оказались бы завышены, а на новом пользователе модель
    работала бы хуже заявленного.
    """
    import time

    columns = feature_columns(frame)
    users = frame["user_id"].unique()
    train_users, test_users = train_test_split(
        users, test_size=test_size, random_state=seed
    )
    train = frame[frame["user_id"].isin(train_users)]
    test = frame[frame["user_id"].isin(test_users)]

    x_train, y_train = train[columns], train["liked"]
    x_test, y_test = test[columns], test["liked"]

    results: dict[str, ModelMetrics] = {}
    fitted: dict[str, Any] = {}

    for name, model in build_candidates().items():
        started = time.perf_counter()
        model.fit(x_train, y_train)
        fit_seconds = time.perf_counter() - started

        predictions = model.predict(x_test)
        probabilities = model.predict_proba(x_test)[:, 1]

        # Средняя абсолютная ошибка по шкале оценок: вероятность
        # пересчитывается в баллы, чтобы сравнить модель с исходной
        # пятибалльной шкалой пользователя.
        predicted_rating = 1.0 + 4.0 * probabilities
        mae = mean_absolute_error(test["rating"], predicted_rating)

        cv_scores = cross_val_score(
            model, x_train, y_train, cv=4, scoring="f1", n_jobs=-1
        )

        results[name] = ModelMetrics(
            name=name,
            accuracy=float(accuracy_score(y_test, predictions)),
            precision=float(precision_score(y_test, predictions, zero_division=0)),
            recall=float(recall_score(y_test, predictions, zero_division=0)),
            f1=float(f1_score(y_test, predictions, zero_division=0)),
            roc_auc=float(roc_auc_score(y_test, probabilities)),
            cv_f1_mean=float(cv_scores.mean()),
            cv_f1_std=float(cv_scores.std()),
            mae_rating=float(mae),
            fit_seconds=float(fit_seconds),
        )
        fitted[name] = model

    best_name = max(results, key=lambda key: results[key].f1)
    best_model = fitted[best_name]

    predictions = best_model.predict(x_test)
    matrix = confusion_matrix(y_test, predictions)
    report = classification_report(
        y_test,
        predictions,
        target_names=["не понравится", "понравится"],
        zero_division=0,
        output_dict=True,
    )

    details = {
        "best_model": best_name,
        "feature_count": len(columns),
        "features": columns,
        "train_rows": int(len(train)),
        "test_rows": int(len(test)),
        "train_users": int(len(train_users)),
        "test_users": int(len(test_users)),
        "liked_share": float(frame["liked"].mean()),
        "confusion_matrix": matrix.tolist(),
        "classification_report": report,
        "feature_importances": _feature_importances(best_model, columns),
    }
    return results, best_model, details


def _feature_importances(model: Any, columns: list[str]) -> list[dict[str, Any]]:
    """Важность признаков, если модель ее предоставляет."""
    estimator = model.named_steps["model"] if isinstance(model, Pipeline) else model
    if hasattr(estimator, "feature_importances_"):
        values = estimator.feature_importances_
    elif hasattr(estimator, "coef_"):
        values = np.abs(estimator.coef_[0])
    else:
        return []
    pairs = sorted(zip(columns, values), key=lambda item: item[1], reverse=True)
    return [{"feature": name, "importance": float(value)} for name, value in pairs]


# =====================================================================
# Сохранение и загрузка модели
# =====================================================================


def save_artifacts(
    frame: pd.DataFrame,
    model: Any,
    results: dict[str, ModelMetrics],
    details: dict[str, Any],
) -> None:
    import joblib

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(DATASET_PATH, index=False, encoding="utf-8")
    joblib.dump({"model": model, "features": details["features"]}, MODEL_PATH)
    payload = {
        "models": {name: asdict(metrics) for name, metrics in results.items()},
        "details": details,
    }
    METRICS_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


class PreferenceModel:
    """Обученная модель предпочтений, готовая к предсказанию."""

    def __init__(self, model: Any, features: list[str]) -> None:
        self._model = model
        self._features = features

    @classmethod
    def load(cls, path: Path | None = None) -> "PreferenceModel":
        import joblib

        target = path or MODEL_PATH
        if not target.is_file():
            raise FileNotFoundError(
                f"Модель не обучена: {target} отсутствует. "
                "Выполните: python src/ml_model.py"
            )
        payload = joblib.load(target)
        return cls(payload["model"], payload["features"])

    @property
    def feature_names(self) -> list[str]:
        return list(self._features)

    def predict_probability(
        self,
        user: SyntheticUser,
        recipes: list[dict[str, Any]],
    ) -> dict[str, float]:
        """Вероятность положительной оценки для каждого рецепта."""
        if not recipes:
            return {}
        rows = [_build_row(0, user, recipe) for recipe in recipes]
        frame = pd.DataFrame(rows)
        for column in self._features:
            if column not in frame.columns:
                frame[column] = 0
        probabilities = self._model.predict_proba(frame[self._features])[:, 1]
        return {
            str(recipe["id"]): float(probability)
            for recipe, probability in zip(recipes, probabilities)
        }

    def predict_rating(
        self,
        user: SyntheticUser,
        recipes: list[dict[str, Any]],
    ) -> dict[str, float]:
        """Предсказанная оценка по пятибалльной шкале."""
        return {
            recipe_id: 1.0 + 4.0 * probability
            for recipe_id, probability in self.predict_probability(user, recipes).items()
        }


def user_from_profile(profile: dict[str, Any], taste_weights: dict[str, float] | None = None) -> SyntheticUser:
    """Собрать профиль для модели из профиля пользователя в базе знаний.

    Вкусовые предпочтения в базе знаний не хранятся: это и есть та
    часть знаний, которую экспертные правила выразить не могут. Если
    предпочтения не заданы явно, принимаются нейтральными - модель
    тогда опирается на остальные признаки.
    """
    weights = taste_weights or {taste: 0.0 for taste in TASTES}
    skill = profile.get("skill", "amateur")
    time_limit = int(profile.get("time_limit") or 120)
    return SyntheticUser(
        taste_weights={taste: float(weights.get(taste, 0.0)) for taste in TASTES},
        target_kcal=float(profile.get("target_kcal") or 450.0),
        skill_rank=SKILL_RANKS.get(str(skill), 2),
        time_limit=time_limit,
        favourite_class=str(profile.get("favourite_class") or "main"),
        hurry=1 if time_limit <= 30 else 0,
        season=str(profile.get("season") or "autumn"),
    )


# =====================================================================
# Графики для пояснительной записки
# =====================================================================


def plot_reports(results: dict[str, ModelMetrics], details: dict[str, Any]) -> list[Path]:
    """Построить графики сравнения моделей и важности признаков."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    images_dir = PROJECT_ROOT / "docs" / "img"
    images_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    # --- Сравнение моделей по метрикам ---
    names = list(results)
    metrics = ["accuracy", "precision", "recall", "f1", "roc_auc"]
    labels = ["Точность", "Precision", "Recall", "F1-мера", "ROC AUC"]
    positions = np.arange(len(metrics))
    width = 0.8 / len(names)

    figure, axes = plt.subplots(figsize=(10, 5))
    for index, name in enumerate(names):
        values = [getattr(results[name], metric) for metric in metrics]
        axes.bar(positions + index * width, values, width, label=name)
    axes.set_xticks(positions + width * (len(names) - 1) / 2)
    axes.set_xticklabels(labels)
    axes.set_ylim(0, 1.05)
    axes.set_ylabel("Значение метрики")
    axes.set_title("Сравнение моделей предсказания пользовательской оценки")
    axes.legend(loc="lower right", fontsize=8)
    axes.grid(axis="y", alpha=0.3)
    figure.tight_layout()
    path = images_dir / "ml_models_comparison.png"
    figure.savefig(path, dpi=150)
    plt.close(figure)
    created.append(path)

    # --- Важность признаков ---
    importances = details.get("feature_importances", [])[:15]
    if importances:
        figure, axes = plt.subplots(figsize=(9, 6))
        feature_names = [row["feature"] for row in importances][::-1]
        values = [row["importance"] for row in importances][::-1]
        axes.barh(feature_names, values, color="#4a7ebb")
        axes.set_xlabel("Важность признака")
        axes.set_title(f"Пятнадцать важнейших признаков модели: {details['best_model']}")
        axes.grid(axis="x", alpha=0.3)
        figure.tight_layout()
        path = images_dir / "ml_feature_importance.png"
        figure.savefig(path, dpi=150)
        plt.close(figure)
        created.append(path)

    # --- Матрица ошибок ---
    matrix = np.array(details.get("confusion_matrix", []))
    if matrix.size:
        figure, axes = plt.subplots(figsize=(5, 4.5))
        image = axes.imshow(matrix, cmap="Blues")
        axes.set_xticks([0, 1], ["не понравится", "понравится"])
        axes.set_yticks([0, 1], ["не понравится", "понравится"])
        axes.set_xlabel("Предсказание модели")
        axes.set_ylabel("Истинная оценка")
        axes.set_title(f"Матрица ошибок: {details['best_model']}")
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                axes.text(
                    j,
                    i,
                    str(matrix[i, j]),
                    ha="center",
                    va="center",
                    color="white" if matrix[i, j] > matrix.max() / 2 else "black",
                )
        figure.colorbar(image, ax=axes, shrink=0.8)
        figure.tight_layout()
        path = images_dir / "ml_confusion_matrix.png"
        figure.savefig(path, dpi=150)
        plt.close(figure)
        created.append(path)

    return created


# =====================================================================
# Точка входа
# =====================================================================


def main(users: int = 400, with_plots: bool = True) -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

    print("Получение признаков рецептов из базы знаний на Prolog...")
    try:
        sys.path.insert(0, str(PROJECT_ROOT / "src"))
        from prolog_bridge import KnowledgeBase

        kb = KnowledgeBase()
        recipes = fetch_recipe_features(kb)
        print(f"  получено рецептов: {len(recipes)}")
    except Exception as error:
        print(f"  база знаний недоступна ({error}), используется сохраненный срез")
        recipes = fetch_recipe_features(None)

    print(f"Генерация обучающей выборки: {users} пользователей x {len(recipes)} рецептов...")
    frame = generate_dataset(recipes, users=users)
    print(f"  строк: {len(frame)}, доля положительных оценок: {frame['liked'].mean():.3f}")

    print("Обучение и сравнение моделей...")
    results, best_model, details = train_and_compare(frame)

    header = f"{'Модель':<26}{'Accuracy':>10}{'Precision':>11}{'Recall':>9}{'F1':>8}{'ROC AUC':>10}{'MAE':>8}"
    print()
    print(header)
    print("-" * len(header))
    for name, metrics in results.items():
        print(
            f"{name:<26}{metrics.accuracy:>10.3f}{metrics.precision:>11.3f}"
            f"{metrics.recall:>9.3f}{metrics.f1:>8.3f}{metrics.roc_auc:>10.3f}"
            f"{metrics.mae_rating:>8.3f}"
        )
    print()
    print(f"Выбрана модель: {details['best_model']}")
    print(f"Признаков: {details['feature_count']}, обучение на {details['train_users']} пользователях")
    print("Важнейшие признаки:")
    for row in details["feature_importances"][:8]:
        print(f"  {row['feature']:<28}{row['importance']:.4f}")

    save_artifacts(frame, best_model, results, details)
    print()
    print(f"Выборка сохранена:  {DATASET_PATH}")
    print(f"Модель сохранена:   {MODEL_PATH}")
    print(f"Метрики сохранены:  {METRICS_PATH}")

    if with_plots:
        try:
            created = plot_reports(results, details)
            for path in created:
                print(f"График сохранен:    {path}")
        except Exception as error:
            print(f"Графики не построены: {error}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
