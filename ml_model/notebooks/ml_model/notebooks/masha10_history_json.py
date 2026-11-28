from pathlib import Path
import pandas as pd

p = Path(__file__).resolve()
REPO_ROOT = next(parent for parent in p.parents if (parent / "ml_model" / "shared").exists())
SHARED = REPO_ROOT / "ml_model" / "shared"
DELIVERY = REPO_ROOT / "ml_model" / "delivery"
DASH_DIR = SHARED / "dash_data"
DASH_DIR.mkdir(exist_ok=True)

# 1. Загружаем транзакционные агрегаты, категории и итоговые сегменты Афины
agg = pd.read_csv(SHARED / "agg.csv", sep=";")
cats = pd.read_csv(SHARED / "categories.csv", sep=";")
segs = pd.read_csv(DELIVERY / "segments.csv", sep=";")[["user_id", "segment_id"]]

# Оставляем только положительные покупки (n_tx считаем по всем строкам или по spend > 0)
hist = (
    agg[agg["spend"] > 0]
    .merge(segs, on="user_id", how="inner")
    .groupby(["month", "segment_id", "category_id"], as_index=False)
    .agg(
        spend_rub=("spend", "sum"),
        n_purchases=("n_tx", "sum"),
    )
    .merge(cats[["category_id", "name", "eligible"]], on="category_id", how="left")
    .rename(columns={"name": "category_name"})
    .sort_values(["month", "segment_id", "category_id"])
)

hist["spend_rub"] = hist["spend_rub"].round(2)
hist["is_campaign_period"] = hist["month"].str.startswith("2025-")

# 2. Сохраняем в JSON (для фронта) и CSV (на всякий случай)
hist.to_json(DASH_DIR / "history_spend.json", orient="records", force_ascii=False, indent=2)
hist.to_csv(DASH_DIR / "history_spend.csv", sep=";", index=False)

months = sorted(hist["month"].unique())
print(f"Доступные периоды ({len(months)} мес.): от {months[0]} до {months[-1]}")
print("Сегменты в файле:", sorted(hist["segment_id"].unique().tolist()))
print("Всего строк в history_spend.json:", len(hist))
print("Сохранено в:", DASH_DIR / "history_spend.json")