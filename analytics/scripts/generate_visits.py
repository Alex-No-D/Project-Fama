import random
from pathlib import Path
from datetime import datetime, timedelta
import pandas as pd

random.seed(42)

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

SUBJECTS = ["Python", "Алгоритмы", "Матанализ", "Физика", "Базы данных",
    "Дискретная математика", "Теория вероятностей", "Линейная алгебра",
    "Компьютерные сети", "Операционные системы", "Веб-разработка",
    "Машинное обучение",
]
PAGES = ["/", "/upload", "/lecture/1", "/lecture/2", "/lecture/3",
         "/lecture/4", "/lecture/5", "/search", "/stats"]

# Длительности по действиям (секунды)
DURATIONS = {
    "view_home":       (5, 30),
    "upload_lecture":  (10, 60),
    "view_lecture":    (300, 900),
    "view_transcript": (180, 600),
    "view_summary":    (300, 1200),
    "search":          (10, 60),
    "download":        (2, 10),
}

ACTIONS = list(DURATIONS.keys())
ACTION_WEIGHTS = [15, 5, 20, 15, 25, 10, 10]
START_DATE = datetime(2026, 9, 1)
DAYS_RANGE = 90


def pick_subject() -> str:
    """Равномерный выбор предмета."""
    return random.choice(SUBJECTS)


def pick_action() -> str:
    """Взвешенный выбор действия (чаще смотрят лекции и конспекты)"""
    return random.choices(ACTIONS, weights=ACTION_WEIGHTS)[0]


def make_visit(user_id: str, is_new: bool) -> dict:
    """Создать один визит (одно действие пользователя)"""
    date = START_DATE + timedelta(days=random.randint(0, DAYS_RANGE - 1))

    # Активность выше днём и вечером
    hour = random.choices(
        range(24),
        weights=[1,1,1,1,1,2,4,6,8,9,8,7,6,5,6,7,8,9,10,9,7,5,3,2],
    )[0]
    time = f"{hour:02d}:{random.randint(0, 59):02d}"

    action = pick_action()
    dur_min, dur_max = DURATIONS[action]
    duration = random.randint(dur_min, dur_max)

    return {
        "user_id": user_id,
        "date": date.date(),
        "time": time,
        "page": random.choice(PAGES),
        "action": action,
        "duration_sec": duration,
        "is_new_user": is_new,
        "subject": pick_subject(),
    }


def generate():
    rows = []

    """1. Одноразовые: 60% (150 пользователей) """
    for i in range(150):
        user_id = f"u_onetime_{i:03d}"
        rows.append(make_visit(user_id, is_new=True))

    """2. Средние: 30% (75 пользователей), 2–5 визитов"""
    for i in range(75):
        user_id = f"u_regular_{i:03d}"
        visits = random.randint(2, 5)
        for v in range(visits):
            rows.append(make_visit(user_id, is_new=(v == 0)))

    """3. Постоянные: 10% (25 пользователей), 5+ визитов"""
    for i in range(25):
        user_id = f"u_power_{i:03d}"
        visits = random.randint(5, 20)
        for v in range(visits):
            rows.append(make_visit(user_id, is_new=(v == 0)))

    df = pd.DataFrame(rows)
    df = df.sort_values(["date", "time"]).reset_index(drop=True)
    df.to_csv(DATA_DIR / "visits.csv", index=False)

    """ Сводка """
    total = len(df)
    users = df["user_id"].nunique()
    returning = (df.groupby("user_id").size() >= 2).sum()
    return_rate = round(returning / users * 100, 1)
    print(f"Посещений сгенерировано:   {total}")
    print(f"Уникальных пользователей:  {users}")
    print(f"Вернувшихся (2+ визита):   {returning}")
    print(f"Возвращаемость:            {return_rate}%")
    print()
    print("Распределение по предметам:")
    print(df["subject"].value_counts().to_string())
    print()
    print("Среднее время по действиям (сек):")
    print(df.groupby("action")["duration_sec"].mean().round(1).to_string())

if __name__ == "__main__":
    generate()