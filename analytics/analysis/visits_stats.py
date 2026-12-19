from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PLOTS = ROOT / "static" / "plots" #папка для графиков
PLOTS.mkdir(parents=True, exist_ok=True)

"""Загрузка данных для графиков"""
def load_visits():
    df = pd.read_csv(DATA / "visits.csv")
    df["date"] = pd.to_datetime(df["date"])
    df["hour"] = df["time"].str[:2].astype(int)
    return df

"""Посещения по дням"""
def plot_daily(df):
    daily = df.groupby("date").size()
    plt.figure(figsize=(12, 4))
    plt.plot(daily.index, daily.values, color="#4C72B0")
    plt.title("Посещения по дням")
    plt.xlabel("Дата")
    plt.ylabel("Количество посещений")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(PLOTS / "visits_daily.png", dpi=120)
    plt.close()

"""Активность по часам"""
def plot_hourly(df):
    hourly = df["hour"].value_counts().sort_index()
    plt.figure(figsize=(10, 5))
    plt.bar(hourly.index, hourly.values, color="#55A868")
    plt.title("Активность по часам")
    plt.xlabel("Час")
    plt.ylabel("Посещения")
    plt.grid(True, alpha=0.3)
    plt.xticks(range(0, 24, 2))
    plt.tight_layout()
    plt.savefig(PLOTS / "visits_hourly.png", dpi=120)
    plt.close()

"""Посещения по предметам"""
def plot_by_subject(df):
    subjects = df["subject"].value_counts()
    plt.figure(figsize=(12, 6))
    plt.barh(subjects.index[::-1], subjects.values[::-1], color="#C44E52")
    plt.title("Посещения по предметам")
    plt.xlabel("Количество посещений")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(PLOTS / "visits_by_subject.png", dpi=120)
    plt.close()

def compute_summary(df):
    total = len(df)
    users = df["user_id"].nunique()
    returning_users = (df.groupby("user_id").size() >= 2).sum()
    return_rate = round(returning_users / users * 100, 1)
    new_rate = round(df["is_new_user"].mean() * 100, 1)
    return {
        "total_visits": total,
        "unique_users": users,
        "return_rate": return_rate,
        "new_user_rate": new_rate,
    }

def main():
    df = load_visits()
    plot_daily(df)
    plot_hourly(df)
    plot_by_subject(df)
    print(f"Графики сохранены в: {PLOTS}")

if __name__ == "__main__":
    main()