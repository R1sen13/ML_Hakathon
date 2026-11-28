from pathlib import Path
import pandas as pd

p = Path(__file__).resolve()
BASE_DIR = next(parent for parent in p.parents if (parent / "shared").exists())
DATA_DIR = BASE_DIR / "shared"

agg24 = pd.read_csv(DATA_DIR / "agg.csv", sep=";")
agg24 = agg24[agg24["month"].str.startswith("2024-") & (agg24["spend"] > 0)]
cats = pd.read_csv(DATA_DIR / "categories.csv", sep=";")
b_cls = pd.read_csv(DATA_DIR / "behavior_classes.csv", sep=";")
users = pd.read_csv(DATA_DIR / "users.csv", sep=";")

# Выбираем итоговые сегменты: либо segments.csv Афины, либо behavior_class
seg_file = DATA_DIR / "segments.csv"
if seg_file.exists():
    segs = pd.read_csv(seg_file, sep=";")[["user_id", "segment_id"]]
    seg_col = "segment_id"
else:
    segs = b_cls[["user_id", "behavior_class"]].rename(columns={"behavior_class": "segment_id"})
    seg_col = "segment_id"

# Годовые и среднемесячные траты каждого клиента
u_spend = agg24.groupby("user_id", as_index=False)["spend"].sum()
df_u = users[["user_id"]].merge(segs, on="user_id", how="left").merge(u_spend, on="user_id", how="left").fillna({"spend": 0.0})
df_u["monthly_spend"] = df_u["spend"] / 12.0

# Топ-3 категории для каждого сегмента
top_cats = (
    agg24.merge(segs, on="user_id", how="inner")
    .merge(cats[["category_id", "name"]], on="category_id", how="left")
    .groupby(["segment_id", "name"], as_index=False)["spend"].sum()
    .sort_values(["segment_id", "spend"], ascending=[True, False])
    .groupby("segment_id")["name"]
    .apply(lambda s: ", ".join(s.head(3)))
    .reset_index(name="top_categories")
)

# Поведенческие характеристики (доля volatile/sleeping и cv)
beh = (
    df_u.merge(b_cls[["user_id", "behavior_class", "cv_spend"]], on="user_id", how="left")
    .groupby("segment_id", as_index=False)
    .agg(
        n_clients=("user_id", "count"),
        mean_monthly_spend=("monthly_spend", "mean"),
        median_monthly_spend=("monthly_spend", "median"),
        mean_cv=("cv_spend", "mean"),
        volatile_share_pct=("behavior_class", lambda s: (s == "volatile").mean() * 100),
    )
    .merge(top_cats, on="segment_id", how="left")
)

descriptions = {
    "stable": ("Стабильные покупатели", "Регулярные ежемесячные траты, низкая волатильность (cv ~0.18)"),
    "volatile": ("Хаотичные покупатели", "Высокий разброс трат от месяца к месяцу (cv ~0.46), слабее отклик"),
    "sleeping": ("Спящие клиенты", "Нулевые траты в 2024 году (s0 = 0), включая клиента 199"),
}
beh["segment_name"] = beh["segment_id"].map(lambda x: descriptions.get(x, (f"Сегмент {x}", ""))[0])
beh["description"] = beh["segment_id"].map(lambda x: descriptions.get(x, ("", "Кластер по профилю трат 2024"))[1])

beh.round(2).to_csv(DATA_DIR / "segment_stats.csv", sep=";", index=False)
print("Сохранено в ml_model/shared/segment_stats.csv:")
print(beh[["segment_id", "segment_name", "n_clients", "mean_monthly_spend", "median_monthly_spend", "top_categories"]].round(1).to_string(index=False))