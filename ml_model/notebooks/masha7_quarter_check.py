from pathlib import Path
import pandas as pd

p = Path(__file__).resolve()
BASE_DIR = next(parent for parent in p.parents if (parent / "shared").exists())
DATA_DIR = BASE_DIR / "shared"

agg = pd.read_csv(DATA_DIR / "agg.csv", sep=";")
b_cls = pd.read_csv(DATA_DIR / "behavior_classes.csv", sep=";")
eff_all = pd.read_csv(DATA_DIR / "effects_overall.csv", sep=";")
eff_cls = pd.read_csv(DATA_DIR / "effects_by_class.csv", sep=";")

# 1. ЭКОНОМИКА ЗА КВАРТАЛ (3 МЕСЯЦА) В РУБЛЯХ НА 1 КЛИЕНТА
q = eff_all.copy()
q["extra_revenue_3m_rub"] = q["m_c"] * q["uplift_rub"] * 3.0
q["cashback_payout_3m_rub"] = (q["rate_pct"] / 100.0) * q["mean_spend"] * 3.0
q["net_profit_3m_rub"] = q["extra_revenue_3m_rub"] - q["cashback_payout_3m_rub"]
q["budget_cost_3m_rub"] = (q["rate_pct"] / 100.0) * 3.0 * q["mean_s0"]
q.to_csv(DATA_DIR / "profit_quarter.csv", sep=";", index=False)

print("=== 1. НАДЕЖНОСТЬ ЭФФЕКТОВ (из 107 пар категория x ставка) ===")
print("Положительный прирост (uplift > 0):", (q["uplift_rub"] > 0).sum())
print("Отрицательный прирост (uplift <= 0):", (q["uplift_rub"] <= 0).sum())
print("Мало наблюдений (n_obs < 30):", (q["n_obs"] < 30).sum())
print("Прибыльных для банка за квартал (net_profit_3m > 0):", (q["net_profit_3m_rub"] > 0).sum())

print("\nТоп-5 прибыльных за КВАРТАЛ (руб./клиент за 3 мес.):")
cols = ["name", "rate_pct", "n_obs", "extra_revenue_3m_rub", "cashback_payout_3m_rub", "net_profit_3m_rub", "budget_cost_3m_rub"]
print(q.sort_values("net_profit_3m_rub", ascending=False)[cols].head(5).round(2).to_string(index=False))

# 2. ПОВЕДЕНЧЕСКИЕ КЛАССЫ + РАЗНООБРАЗИЕ КАТЕГОРИЙ (2024 год)
agg24 = agg[agg["month"].str.startswith("2024-") & (agg["spend"] > 0)]
cat_div = agg24.groupby(["user_id", "month"], as_index=False)["category_id"].nunique()
user_div = cat_div.groupby("user_id", as_index=False)["category_id"].mean().rename(columns={"category_id": "avg_cats_per_month"})
total_cats = agg24.groupby("user_id", as_index=False)["category_id"].nunique().rename(columns={"category_id": "unique_cats_2024"})

cls_summary = (
    b_cls
    .merge(user_div, on="user_id", how="left")
    .merge(total_cats, on="user_id", how="left")
    .fillna(0)
    .groupby("behavior_class", as_index=False)
    .agg(
        clients=("user_id", "count"),
        mean_monthly_spend=("mean_m_spend", "mean"),
        mean_cv=("cv_spend", "mean"),
        avg_cats_month=("avg_cats_per_month", "mean"),
        unique_cats_year=("unique_cats_2024", "mean"),
    )
)
print("\n=== 2. ПРОФИЛЬ КЛАССОВ ПОВЕДЕНИЯ (2024) ===")
print(cls_summary.round(2).to_string(index=False))

# 3. СРАВНЕНИЕ ОТКЛИКА НА КЭШБЭК ПО КЛАССАМ (где эффект сильнее?)
eff_cls_summary = (
    eff_cls[eff_cls["n_obs"] >= 30]
    .groupby("behavior_class", as_index=False)
    .agg(
        valid_cells=("n_obs", "count"),
        mean_uplift_rub=("uplift_rub", "mean"),
        mean_profit_month=("profit_per_client_month", "mean"),
    )
)
print("\n=== 3. РЕАКЦИЯ НА КЭШБЭК ПО КЛАССАМ (ячейки с n_obs >= 30) ===")
print(eff_cls_summary.round(2).to_string(index=False))