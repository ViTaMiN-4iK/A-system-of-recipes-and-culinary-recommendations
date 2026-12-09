"""Единая точка входа системы рецептов и кулинарных рекомендаций.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Модуль запускает нужную часть системы по имени команды:

    python src/app.py gui          графический интерфейс (по умолчанию)
    python src/app.py cli          консольный интерфейс
    python src/app.py check        проверка окружения и самодиагностика
    python src/app.py train        обучение модели предпочтений
    python src/app.py experiment   эксперимент по сравнению стратегий
    python src/app.py net          построение схем семантической сети
    python src/app.py ontology     построение онтологии OWL и проверка ризонером
    python src/app.py tests        прогон всех тестов (Prolog и Python)
    python src/app.py demo         демонстрационный сценарий в консоли
    python src/app.py diagrams     построение схем архитектуры
    python src/app.py scenarios    прогон тестовых сценариев и запись протоколов
    python src/app.py docx         сборка пояснительной записки
    python src/app.py all          полный цикл подготовки всех артефактов
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

SWIPL_CANDIDATES = (
    Path(r"D:\Program\SWI-Prolog\swipl\bin\swipl.exe"),
    Path(r"C:\Program Files\swipl\bin\swipl.exe"),
    Path("/usr/bin/swipl"),
    Path("/usr/local/bin/swipl"),
)


def find_swipl() -> Path | None:
    """Найти исполняемый файл SWI-Prolog для запуска тестов базы знаний."""
    import shutil

    found = shutil.which("swipl")
    if found:
        return Path(found)
    for candidate in SWIPL_CANDIDATES:
        if candidate.is_file():
            return candidate
    return None


# =====================================================================
# Команды
# =====================================================================


def run_gui() -> int:
    from gui import main

    return main()


def run_cli() -> int:
    from cli import main

    return main()


def run_train() -> int:
    from ml_model import main

    return main()


def run_experiment() -> int:
    from hybrid import main

    return main()


def run_net() -> int:
    from semantic_net import main

    return main()


def run_ontology() -> int:
    from ontology import main

    return main()


def _run_tool(module_name: str) -> int:
    """Запустить модуль из каталога tools как отдельный процесс.

    Отдельный процесс нужен из-за matplotlib и Word: оба оставляют
    после себя состояние, которое мешает последующим шагам, если
    выполнять все в одном процессе.
    """
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "tools" / module_name)],
        encoding="utf-8",
        errors="replace",
    )
    return result.returncode


def run_diagrams() -> int:
    return _run_tool("make_diagrams.py")


def run_scenarios() -> int:
    return _run_tool("make_transcripts.py")


def run_docx() -> int:
    return _run_tool("build_docx.py")


def run_screenshots() -> int:
    return _run_tool("make_screenshots.py")


def run_check() -> int:
    """Проверка окружения: платформа, библиотеки, база знаний, артефакты."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    print("ПРОВЕРКА ОКРУЖЕНИЯ")
    print("=" * 70)

    ok = True

    print(f"Python:            {sys.version.split()[0]}")
    swipl = find_swipl()
    if swipl:
        try:
            result = subprocess.run(
                [str(swipl), "--version"], capture_output=True, text=True, timeout=30
            )
            print(f"SWI-Prolog:        {result.stdout.strip() or 'найден'}")
            print(f"                   {swipl}")
        except Exception as error:
            print(f"SWI-Prolog:        найден, но не запускается ({error})")
            ok = False
    else:
        print("SWI-Prolog:        НЕ НАЙДЕН")
        ok = False

    print()
    print("БИБЛИОТЕКИ PYTHON")
    required = {
        "pyswip": "мост Python и Prolog",
        "sklearn": "машинное обучение",
        "pandas": "обработка выборки",
        "numpy": "численные расчеты",
        "networkx": "семантическая сеть",
        "matplotlib": "построение схем",
        "owlready2": "онтология OWL",
        "joblib": "сохранение модели",
        "tkinter": "графический интерфейс",
    }
    for module, purpose in required.items():
        try:
            __import__(module)
            status = "установлена"
        except Exception:
            status = "НЕ УСТАНОВЛЕНА"
            ok = False
        print(f"  {module:<14}{status:<18}{purpose}")

    print()
    print("БАЗА ЗНАНИЙ")
    try:
        from prolog_bridge import KnowledgeBase, describe_environment

        for key, value in describe_environment().items():
            print(f"  {key:<18}{value}")
        kb = KnowledgeBase()
        statistics = kb.statistics().get("statistics", {})
        print(f"  загружена, рецептов: {statistics.get('recipes')}, "
              f"продуктов: {statistics.get('products')}")
        cookable = kb.can_cook()
        print(f"  на профиле по умолчанию доступно блюд: {len(cookable)}")
    except Exception as error:
        print(f"  ОШИБКА ЗАГРУЗКИ: {error}")
        ok = False

    print()
    print("АРТЕФАКТЫ")
    artifacts = {
        "data/preference_model.joblib": "обученная модель предпочтений",
        "data/ml_metrics.json": "метрики качества моделей",
        "data/hybrid_experiment.json": "результаты эксперимента",
        "data/recipes.owl": "онтология для Protege",
        "data/semantic_net.json": "семантическая сеть",
    }
    for relative, purpose in artifacts.items():
        path = PROJECT_ROOT / relative
        mark = "есть" if path.is_file() else "нет (будет создан)"
        print(f"  {relative:<34}{mark:<20}{purpose}")

    print()
    print("ИТОГ:", "окружение готово к работе" if ok else "есть незакрытые проблемы")
    return 0 if ok else 1


def run_tests() -> int:
    """Прогон тестов базы знаний на Prolog и тестов слоя интеграции."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    failures = 0

    print("ТЕСТЫ БАЗЫ ЗНАНИЙ (plunit)")
    print("=" * 70)
    swipl = find_swipl()
    if swipl is None:
        print("SWI-Prolog не найден, тесты базы знаний пропущены.")
        failures += 1
    else:
        result = subprocess.run(
            [
                str(swipl),
                "-q",
                "-g",
                "run_tests",
                "-t",
                "halt",
                str(PROJECT_ROOT / "kb" / "main.pl"),
                str(PROJECT_ROOT / "tests" / "test_kb.pl"),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        output = (result.stdout or "") + (result.stderr or "")
        passed = output.count("passed")
        failed = output.count("failed")
        print(f"Пройдено проверок: {passed}, провалено: {failed}")
        if failed or result.returncode != 0:
            print(output[-4000:])
            failures += 1

    print()
    print("ТЕСТЫ СЛОЯ ИНТЕГРАЦИИ (JSON-API и PySWIP)")
    print("=" * 70)
    result = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "tests" / "test_api.py")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print((result.stdout or "").strip())
    if result.returncode != 0:
        print((result.stderr or "")[-3000:])
        failures += 1

    print()
    print("ИТОГ:", "все тесты пройдены" if failures == 0 else f"не пройдено групп: {failures}")
    return 0 if failures == 0 else 1


def run_demo() -> int:
    """Демонстрационный сценарий из базы знаний в консоли SWI-Prolog."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    swipl = find_swipl()
    if swipl is None:
        print("SWI-Prolog не найден.")
        return 1
    result = subprocess.run(
        [str(swipl), "-q", "-g", "demo", "-t", "halt", str(PROJECT_ROOT / "kb" / "main.pl")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(result.stdout)
    if result.stderr.strip():
        print(result.stderr)
    return result.returncode


def run_all() -> int:
    """Полный цикл подготовки артефактов системы."""
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    steps = [
        ("Проверка окружения", run_check),
        ("Обучение модели предпочтений", run_train),
        ("Эксперимент по сравнению стратегий", run_experiment),
        ("Построение схем семантической сети", run_net),
        ("Построение онтологии и проверка ризонером", run_ontology),
        ("Построение схем архитектуры", run_diagrams),
        ("Прогон тестовых сценариев", run_scenarios),
        ("Прогон тестов", run_tests),
        ("Сборка пояснительной записки", run_docx),
    ]
    for name, action in steps:
        print()
        print("#" * 70)
        print(f"# {name}")
        print("#" * 70)
        code = action()
        if code != 0:
            print(f"Шаг завершился с кодом {code}, выполнение продолжено.")
    return 0


COMMANDS = {
    "gui": run_gui,
    "cli": run_cli,
    "check": run_check,
    "train": run_train,
    "experiment": run_experiment,
    "net": run_net,
    "ontology": run_ontology,
    "tests": run_tests,
    "demo": run_demo,
    "diagrams": run_diagrams,
    "scenarios": run_scenarios,
    "docx": run_docx,
    "screenshots": run_screenshots,
    "all": run_all,
}


def main(argv: list[str] | None = None) -> int:
    arguments = argv if argv is not None else sys.argv[1:]
    command = arguments[0] if arguments else "gui"
    action = COMMANDS.get(command)
    if action is None:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        print(__doc__)
        print(f"Неизвестная команда: {command}")
        return 2
    return action()


if __name__ == "__main__":
    raise SystemExit(main())
