"""Снятие скриншотов графического интерфейса для пояснительной записки.

Вариант 30. Курсовая работа по дисциплине "Языки инженерии знаний".

Скрипт запускает настоящее окно системы, дожидается загрузки базы
знаний, последовательно открывает вкладки и сохраняет изображение
каждой в docs/img. Снимки делаются с работающей системы, а не
собираются вручную: иначе иллюстрации в отчете расходятся с кодом
после первой же правки интерфейса.

Запуск:  python tools/make_screenshots.py

Во время работы на экране появляется окно системы. Трогать мышь
и клавиатуру в это время не нужно: окно закроется само.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

IMAGES_DIR = PROJECT_ROOT / "docs" / "img"

# Вкладка, имя файла и действие, которое нужно выполнить перед снимком.
SHOTS: list[tuple[int, str, str]] = [
    (0, "gui_profile", ""),
    (1, "gui_recommendations", ""),
    (2, "gui_survey", ""),
    (3, "gui_recipe", "show_recipe"),
    (4, "gui_inference_proof", "show_proof"),
    (4, "gui_inference_forward", "show_forward_chain"),
    (5, "gui_frames", "show_frame"),
    (6, "gui_about", ""),
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    from PIL import ImageGrab

    from gui import Application

    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    application = Application()
    application.attributes("-topmost", True)

    state = {"index": 0, "ready": False}

    def capture_window(name: str) -> None:
        """Снять изображение области экрана, занятой окном системы."""
        application.update_idletasks()
        application.update()
        x = application.winfo_rootx()
        y = application.winfo_rooty()
        width = application.winfo_width()
        height = application.winfo_height()
        # Рамка окна в winfo не учитывается, поэтому область слегка
        # расширяется: иначе у снимка срезается правый и нижний край.
        box = (x - 8, y - 32, x + width + 8, y + height + 8)
        image = ImageGrab.grab(bbox=box)
        path = IMAGES_DIR / f"{name}.png"
        image.save(path)
        print(f"Снимок сохранен: {path}")

    def wait_for_load() -> None:
        """Дождаться окончания загрузки базы знаний в фоновом потоке."""
        if application.kb is None:
            application.after(500, wait_for_load)
            return
        state["ready"] = True
        application.after(800, next_shot)

    def next_shot() -> None:
        if state["index"] >= len(SHOTS):
            print("Все снимки сделаны.")
            application.destroy()
            return
        tab, name, action = SHOTS[state["index"]]
        state["index"] += 1

        application.notebook.select(tab)
        if action:
            getattr(application, action)()
        application.after(700, lambda: finish_shot(name))

    def finish_shot(name: str) -> None:
        try:
            capture_window(name)
        except Exception as error:  # pragma: no cover - зависит от окружения
            print(f"Снимок {name} не сделан: {error}")
        application.after(400, next_shot)

    application.after(1000, wait_for_load)
    application.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
