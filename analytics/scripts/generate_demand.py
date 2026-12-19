r"""
Генерация модели спроса на сервис.

Создаёт:
  - data/lectures.csv      — каталог лекций
  - data/demand_model.csv  — прогноз обращений

Логика спроса:
  expected_views = students_enrolled × interest_factor × exam_proximity
                   × type_factor × slides_factor

Экономия времени считается на каждый просмотр:
  total_saved = Σ (estimated_time_saved_min × expected_views) / 60

Запуск (из C:\pythonproject):
    python scripts/generate_demand.py
"""

import random
from pathlib import Path
import numpy as np
import pandas as pd

np.random.seed(42)
random.seed(42)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

"""Справочники"""

SUBJECTS = {
    "Python":      {"students": 60, "exam_week": 15},
    "Алгоритмы":   {"students": 50, "exam_week": 16},
    "Матанализ":   {"students": 80, "exam_week": 17},
    "Физика":      {"students": 70, "exam_week": 17},
    "Базы данных": {"students": 40, "exam_week": 15},
    "Дискретная математика": {"students": 45, "exam_week": 16},
    "Теория вероятностей":   {"students": 55, "exam_week": 17},
    "Линейная алгебра":      {"students": 65, "exam_week": 16},
    "Компьютерные сети":     {"students": 35, "exam_week": 15},
    "Операционные системы":  {"students": 38, "exam_week": 15},
    "Веб-разработка":        {"students": 30, "exam_week": 14},
    "Машинное обучение":     {"students": 25, "exam_week": 18},
}

TOPICS = {
    "Python": ["Управляющие конструкции", "Коллекции", "Функции",
               "Декораторы", "ООП", "Исключения", "Файлы", "NumPy",
               "Pandas", "Matplotlib", "requests", "Асинхронность",
               "Flask", "Регулярные выражения"],
    "Алгоритмы": ["Сортировки", "Рекурсия", "Динамическое программирование",
                  "Графы", "Деревья", "Хеш-таблицы", "Жадные алгоритмы"],
    "Матанализ": ["Пределы", "Производные", "Интегралы", "Ряды",
                  "Дифференциальные уравнения"],
    "Физика": ["Кинематика", "Динамика", "Термодинамика",
               "Электричество", "Оптика"],
    "Базы данных": ["SQL", "Нормализация", "Индексы", "Транзакции",
                    "NoSQL", "Проектирование"],
    "Дискретная математика": ["Множества", "Графы", "Логика",
                              "Комбинаторика", "Булевы функции"],
    "Теория вероятностей": ["Случайные величины", "Распределения",
                            "Матожидание", "Дисперсия", "ЦПТ"],
    "Линейная алгебра": ["Матрицы", "Векторы", "Собственные числа",
                         "Определители", "Системы уравнений"],
    "Компьютерные сети": ["TCP/IP", "HTTP", "DNS", "Маршрутизация"],
    "Операционные системы": ["Процессы", "Память", "Файловые системы",
                             "Потоки", "Планирование"],
    "Веб-разработка": ["HTML/CSS", "JavaScript", "REST API", "Фронтенд"],
    "Машинное обучение": ["Регрессия", "Классификация", "Кластеризация",
                          "Нейросети", "Переобучение"],
}


def generate():
    lectures_rows = []
    demand_rows = []
    lecture_id = 1

    for subject, info in SUBJECTS.items():
        for week, topic in enumerate(TOPICS[subject], start=1):
            for lecture_type in ("lecture", "practice"):
                difficulty = random.randint(2, 5)
                has_slides = random.random() < 0.7

                if lecture_type == "lecture":
                    duration = random.randint(80, 100)
                else:
                    duration = random.randint(60, 90)

                lid = f"L{lecture_id:03d}"

                lectures_rows.append({
                    "lecture_id": lid,
                    "subject": subject,
                    "topic": topic,
                    "duration_min": duration,
                    "lecture_type": lecture_type,
                    "has_slides": has_slides,
                    "year": 2026,
                    "students_enrolled": info["students"],
                    "difficulty": difficulty,
                    "week": week,
                })

                """Модель спроса"""

                interest_factor = 0.5 + difficulty * 0.15

                weeks_to_exam = info["exam_week"] - week
                if weeks_to_exam <= 2:
                    exam_factor = 2.5
                elif weeks_to_exam <= 5:
                    exam_factor = 1.8
                else:
                    exam_factor = 1.0

                type_factor = 1.3 if lecture_type == "practice" else 1.0
                slides_factor = 0.85 if has_slides else 1.15

                base_views = info["students"] * 0.6
                expected_views = int(
                    base_views * interest_factor * exam_factor
                    * type_factor * slides_factor
                )

                full_view_rate = 0.6 + (1 - difficulty / 10) * 0.2
                expected_full_views = int(expected_views * full_view_rate)

                expected_downloads = int(
                    expected_views * (0.2 + random.random() * 0.15)
                )
                expected_searches = int(
                    expected_views * (0.3 + random.random() * 0.2)
                )

                peak_week = info["exam_week"] - random.randint(1, 2)
                time_saved_per_student = max(0, duration - 12)

                demand_rows.append({
                    "lecture_id": lid,
                    "subject": subject,
                    "expected_views": expected_views,
                    "expected_full_views": expected_full_views,
                    "expected_downloads": expected_downloads,
                    "expected_searches": expected_searches,
                    "peak_week": peak_week,
                    "estimated_time_saved_min": time_saved_per_student,
                })

                lecture_id += 1

    df_lectures = pd.DataFrame(lectures_rows)
    df_demand = pd.DataFrame(demand_rows)

    df_lectures.to_csv(DATA_DIR / "lectures.csv", index=False)
    df_demand.to_csv(DATA_DIR / "demand_model.csv", index=False)

    """Сводка"""
    merged = df_lectures.merge(df_demand, on=["lecture_id", "subject"])

    total_views = df_demand["expected_views"].sum()
    total_saved_h = (
        merged["estimated_time_saved_min"] * merged["expected_views"]
    ).sum() / 60

    print(f"Лекций сгенерировано:      {len(df_lectures)}")
    print(f"Ожидаемых обращений:       {total_views:,}")
    print(f"Экономия времени (часов):  {total_saved_h:,.0f}")
    print("\nТоп-5 по спросу:")
    print(
        df_demand.nlargest(5, "expected_views")[
            ["lecture_id", "subject", "expected_views"]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    generate()