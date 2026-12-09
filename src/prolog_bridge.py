"""Мост между логическим ядром на Prolog и прикладным слоем на Python.

Вариант 30. Система рецептов и кулинарных рекомендаций.
Курсовая работа по дисциплине "Языки инженерии знаний".

Модуль решает три задачи.

1. Находит установленную платформу SWI-Prolog. Библиотека PySWIP ищет
   библиотеку libswipl по переменной окружения SWI_HOME_DIR, по PATH
   и по реестру Windows. Если платформа установлена в нестандартный
   каталог и в реестре не зарегистрирована, импорт PySWIP завершается
   ошибкой. Поэтому перед импортом перебирается список известных
   расположений.

2. Загружает базу знаний и предоставляет типизированный доступ к ней.
   Чтение идет через JSON-конверт (предикат api/2 в kb/json_api.pl):
   Prolog сериализует результат вывода, Python получает готовый
   словарь. Запись идет простыми целями установки профиля, все
   аргументы которых - латинские идентификаторы и числа.

3. Измеряет время выполнения запросов. Накопленная статистика
   используется в экспериментальной части пояснительной записки.
"""

from __future__ import annotations

import json
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

# Каталог проекта: на уровень выше каталога src.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
KB_ENTRY_POINT = PROJECT_ROOT / "kb" / "main.pl"

# Известные расположения SWI-Prolog. Первым идет каталог из переменной
# окружения, затем нестандартный каталог установки на машине разработки,
# затем стандартные пути установщика.
CANDIDATE_SWIPL_HOMES: tuple[str, ...] = (
    r"D:\Program\SWI-Prolog\swipl",
    r"C:\Program Files\swipl",
    r"C:\Program Files (x86)\swipl",
    r"/usr/lib/swi-prolog",
    r"/usr/local/lib/swipl",
)


class PrologUnavailableError(RuntimeError):
    """Платформа SWI-Prolog не найдена или PySWIP не смог ее загрузить."""


def _prepare_environment() -> str | None:
    """Подготовить окружение так, чтобы PySWIP нашел libswipl.

    Возвращает путь к обнаруженному каталогу SWI-Prolog либо None,
    если переменные окружения уже настроены и правка не потребовалась.
    """
    if os.environ.get("SWI_HOME_DIR"):
        return os.environ["SWI_HOME_DIR"]

    for home in CANDIDATE_SWIPL_HOMES:
        home_path = Path(home)
        if not home_path.is_dir():
            continue
        bin_dir = home_path / "bin"
        if not bin_dir.is_dir():
            continue
        os.environ["SWI_HOME_DIR"] = str(home_path)
        os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
        return str(home_path)
    return None


def _import_prolog():
    """Импортировать PySWIP, предварительно настроив окружение.

    Сначала выполняется попытка импорта без правки окружения: если
    SWI-Prolog установлен штатно и зарегистрирован в реестре, PySWIP
    найдет его сам. Только при неудаче перебираются известные каталоги.
    """
    try:
        from pyswip import Prolog  # type: ignore import-not-found

        return Prolog
    except Exception:
        pass

    found = _prepare_environment()
    try:
        from pyswip import Prolog  # type: ignore import-not-found

        return Prolog
    except Exception as error:  # pragma: no cover - зависит от окружения
        hint = f" Проверенный каталог: {found}." if found else ""
        raise PrologUnavailableError(
            "Не удалось загрузить SWI-Prolog через PySWIP. "
            "Установите SWI-Prolog с https://www.swi-prolog.org/download/stable "
            "или задайте переменную окружения SWI_HOME_DIR."
            + hint
        ) from error


@dataclass
class QueryStat:
    """Статистика по одному виду запроса для экспериментальной части."""

    name: str
    calls: int = 0
    total_ms: float = 0.0
    samples: list[float] = field(default_factory=list)

    @property
    def mean_ms(self) -> float:
        return self.total_ms / self.calls if self.calls else 0.0

    @property
    def min_ms(self) -> float:
        return min(self.samples) if self.samples else 0.0

    @property
    def max_ms(self) -> float:
        return max(self.samples) if self.samples else 0.0


class KnowledgeBase:
    """Обертка над базой знаний на Prolog.

    Экземпляр класса загружает kb/main.pl и далее работает как фасад:
    прикладной код вызывает методы с понятными именами, не зная ни
    синтаксиса Prolog, ни имен предикатов.
    """

    def __init__(self, kb_path: Path | str | None = None, quiet: bool = True) -> None:
        prolog_class = _import_prolog()
        self._prolog = prolog_class()
        self._stats: dict[str, QueryStat] = {}

        path = Path(kb_path) if kb_path else KB_ENTRY_POINT
        if not path.is_file():
            raise FileNotFoundError(f"База знаний не найдена: {path}")

        if quiet:
            # Приветствие базы знаний печатается в стандартный поток
            # и мешает, когда вызывающая сторона разбирает вывод.
            self._prolog.assertz("kb_quiet")

        # PySWIP передает путь в Prolog как есть, поэтому разделители
        # приводятся к прямым слешам: обратный слеш в Prolog начинает
        # escape-последовательность и путь вида C:\Users\... не разберется.
        self._kb_path = str(path.resolve()).replace(os.sep, "/")
        self._prolog.consult(self._kb_path)
        self.load_default_profile()

    # ------------------------------------------------------------------
    # Низкоуровневые обращения к Prolog
    # ------------------------------------------------------------------

    def _run(self, goal: str, name: str | None = None) -> list[dict[str, Any]]:
        """Выполнить цель и вернуть все решения, замерив время."""
        key = name or goal.split("(", 1)[0]
        started = time.perf_counter()
        try:
            solutions = list(self._prolog.query(goal))
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            stat = self._stats.setdefault(key, QueryStat(name=key))
            stat.calls += 1
            stat.total_ms += elapsed_ms
            stat.samples.append(elapsed_ms)
        return solutions

    def call(self, goal: str) -> bool:
        """Выполнить цель как команду: True, если цель доказана."""
        return bool(self._run(goal))

    def api(self, request: str) -> dict[str, Any]:
        """Выполнить запрос к JSON-API базы знаний.

        request - текст терма запроса на Prolog, например
        'recommendations(5)' или 'card(borsch)'.
        """
        goal = f"api({request}, Json)"
        solutions = self._run(goal, name=f"api:{request.split('(', 1)[0]}")
        if not solutions:
            return {"ok": False, "error": f"запрос не выполнен: {request}"}
        raw = solutions[0]["Json"]
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8")
        try:
            return json.loads(raw)
        except json.JSONDecodeError as error:
            return {"ok": False, "error": f"ответ базы знаний не разобран: {error}"}

    @property
    def query_stats(self) -> dict[str, QueryStat]:
        return self._stats

    def reset_stats(self) -> None:
        self._stats.clear()

    # ------------------------------------------------------------------
    # Установка профиля пользователя
    # ------------------------------------------------------------------

    @staticmethod
    def _atom_list(items: Iterable[str]) -> str:
        """Собрать список Prolog из идентификаторов.

        Идентификаторы базы знаний записаны латиницей и подчеркиваниями,
        то есть являются корректными атомами Prolog и не требуют
        кавычек. Проверка все же выполняется: подстановка в текст цели
        произвольной строки из интерфейса позволила бы передать в Prolog
        посторонний код.
        """
        safe: list[str] = []
        for item in items:
            text = str(item).strip()
            if not text:
                continue
            if not all(ch.isalnum() or ch == "_" for ch in text):
                raise ValueError(f"недопустимый идентификатор: {item!r}")
            if not text[0].islower():
                raise ValueError(f"идентификатор должен начинаться со строчной буквы: {item!r}")
            safe.append(text)
        return "[" + ", ".join(safe) + "]"

    @staticmethod
    def _pantry_list(items: Sequence[tuple[str, Any]] | dict[str, Any]) -> str:
        """Собрать список кладовой: элементы вида продукт-количество."""
        pairs = items.items() if isinstance(items, dict) else items
        parts: list[str] = []
        for product, qty in pairs:
            product = str(product).strip()
            if not all(ch.isalnum() or ch == "_" for ch in product):
                raise ValueError(f"недопустимый идентификатор продукта: {product!r}")
            if qty is None or str(qty).strip() in ("", "unlimited"):
                parts.append(f"{product}-unlimited")
            else:
                parts.append(f"{product}-{int(qty)}")
        return "[" + ", ".join(parts) + "]"

    def load_default_profile(self) -> None:
        self.call("default_profile")

    def reset_profile(self) -> None:
        self.call("reset_profile")

    def set_pantry(self, items: Sequence[tuple[str, Any]] | dict[str, Any]) -> None:
        self.call(f"set_pantry({self._pantry_list(items)})")

    def add_pantry_item(self, product: str, qty: Any = None) -> None:
        amount = "unlimited" if qty in (None, "", "unlimited") else int(qty)
        self.call(f"add_pantry_item({product}, {amount})")

    def remove_pantry_item(self, product: str) -> None:
        self.call(f"remove_pantry_item({product})")

    def set_equipment(self, items: Iterable[str]) -> None:
        self.call(f"set_equipment({self._atom_list(items)})")

    def set_diets(self, items: Iterable[str]) -> None:
        self.call(f"set_diets({self._atom_list(items)})")

    def set_allergens(self, items: Iterable[str]) -> None:
        self.call(f"set_allergens({self._atom_list(items)})")

    def set_disliked(self, items: Iterable[str]) -> None:
        self.call(f"set_disliked({self._atom_list(items)})")

    def set_skill(self, skill: str) -> None:
        self.call(f"set_skill({self._atom_list([skill])[1:-1]})")

    def set_time_limit(self, minutes: int) -> None:
        self.call(f"set_time_limit({int(minutes)})")

    def set_portions(self, portions: int) -> None:
        self.call(f"set_portions({int(portions)})")

    def set_season(self, season: str) -> None:
        self.call(f"set_season({self._atom_list([season])[1:-1]})")

    def clear_season(self) -> None:
        self.call("clear_season")

    def apply_profile(
        self,
        pantry: Sequence[tuple[str, Any]] | dict[str, Any] | None = None,
        equipment: Iterable[str] | None = None,
        diets: Iterable[str] | None = None,
        allergens: Iterable[str] | None = None,
        disliked: Iterable[str] | None = None,
        skill: str | None = None,
        time_limit: int | None = None,
        portions: int | None = None,
        season: str | None = None,
    ) -> None:
        """Применить профиль целиком. Незаданные элементы не меняются."""
        if pantry is not None:
            self.set_pantry(pantry)
        if equipment is not None:
            self.set_equipment(equipment)
        if diets is not None:
            self.set_diets(diets)
        if allergens is not None:
            self.set_allergens(allergens)
        if disliked is not None:
            self.set_disliked(disliked)
        if skill is not None:
            self.set_skill(skill)
        if time_limit is not None:
            self.set_time_limit(time_limit)
        if portions is not None:
            self.set_portions(portions)
        if season is not None:
            self.set_season(season)

    # ------------------------------------------------------------------
    # Запросы к базе знаний
    # ------------------------------------------------------------------

    def ping(self) -> dict[str, Any]:
        return self.api("ping")

    def statistics(self) -> dict[str, Any]:
        return self.api("statistics")

    def catalog(self) -> dict[str, Any]:
        return self.api("catalog")

    def profile(self) -> dict[str, Any]:
        return self.api("profile")

    def recommendations(self, limit: int = 5) -> dict[str, Any]:
        return self.api(f"recommendations({int(limit)})")

    def survey(self) -> dict[str, Any]:
        return self.api("survey")

    def card(self, recipe: str) -> dict[str, Any]:
        return self.api(f"card({recipe})")

    def recipe(self, recipe: str) -> dict[str, Any]:
        return self.api(f"recipe({recipe})")

    def explain(self, recipe: str) -> dict[str, Any]:
        return self.api(f"explain({recipe})")

    def rejection(self, recipe: str) -> dict[str, Any]:
        return self.api(f"rejection({recipe})")

    def proof(self, recipe: str) -> dict[str, Any]:
        return self.api(f"proof({recipe})")

    def scale(self, recipe: str, portions: int) -> dict[str, Any]:
        return self.api(f"scale({recipe}, {int(portions)})")

    def shopping(self, recipe: str, portions: int) -> dict[str, Any]:
        return self.api(f"shopping({recipe}, {int(portions)})")

    def forward_chain(self) -> dict[str, Any]:
        return self.api("forward")

    def frame(self, instance: str) -> dict[str, Any]:
        return self.api(f"frame({instance})")

    def frames(self) -> dict[str, Any]:
        return self.api("frames")

    def menu(self, recipes: Iterable[str]) -> dict[str, Any]:
        return self.api(f"menu({self._atom_list(recipes)})")

    def semantic_net(self) -> dict[str, Any]:
        return self.api("semantic_net")

    def ontology_data(self) -> dict[str, Any]:
        return self.api("ontology")

    def features(self) -> dict[str, Any]:
        return self.api("features")

    # ------------------------------------------------------------------
    # Прямые обращения к предикатам (для демонстрации и отладки)
    # ------------------------------------------------------------------

    def can_cook(self) -> list[str]:
        """Идентификаторы блюд, доступных без замен."""
        return [row["R"] for row in self._run("can_cook(R)", name="can_cook")]

    def raw_query(self, goal: str) -> list[dict[str, Any]]:
        """Выполнить произвольную цель. Используется в режиме отладки."""
        return self._run(goal, name="raw")


def describe_environment() -> dict[str, str]:
    """Сведения об окружении для отчета о работе системы."""
    info = {
        "python": sys.version.split()[0],
        "project_root": str(PROJECT_ROOT),
        "kb_entry_point": str(KB_ENTRY_POINT),
        "swi_home_dir": os.environ.get("SWI_HOME_DIR", "(определяется PySWIP)"),
    }
    try:
        from importlib.metadata import version

        info["pyswip"] = version("pyswip")
    except Exception:
        info["pyswip"] = "не установлен"
    return info


if __name__ == "__main__":
    # Самопроверка моста: загрузка базы знаний и несколько запросов.
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    for key, value in describe_environment().items():
        print(f"{key}: {value}")
    kb = KnowledgeBase()
    print("ping:", kb.ping())
    stats = kb.statistics()
    print("статистика базы знаний:", stats.get("statistics"))
    print("доступно без замен:", kb.can_cook())
    recommendations = kb.recommendations(3)
    for card in recommendations.get("recommendations", []):
        print(f"  {card['score']:>5} {card['name']}")
