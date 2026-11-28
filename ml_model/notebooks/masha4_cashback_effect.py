from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "shared"

# 1. Загружаем таблицы
agg = pd.read_csv(DATA_DIR / "agg.csv", sep=";")
base24 = pd.read_csv(DATA_DIR / "base2024.csv", sep=";")
offers = pd.read_csv(DATA_DIR / "offers_log.csv", sep=";")
cats = pd.read_csv(DATA_DIR / "categories.csv", sep=";")
users = pd.read_csv(DATA_DIR / "users.csv", sep=";")

eligible_cats = cats[cats["eligible"] == 1][["category_id", "name", "m_c", "r_max_pct"]]
months_2025 = sorted(offers["month"].unique())  # 2025-01 ... 2025-09
active_users = users["user_id"].unique()

# 2. Строим полную сетку: клиент x месяц 2025 x eligible-категория (чтобы учесть нулевые траты)
grid = pd.MultiIndex.from_product(
    [active_users, months_2025, eligible_cats["category_id"].tolist()],
    names=["user_id", "month", "category_id"]
).to_frame(index=False)

# 3. Подтягиваем реальные траты 2025, базу s0 (2024) и акции 2025
agg25 = agg[agg["month"].isin(months_2025)][["user_id", "month", "category_id", "spend"]]
df = (
    grid
    .merge(agg25, on=["user_id", "month", "category_id"], how="left")
    .merge(base24[["user_id", "category_id", "s0"]], on=["user_id", "category_id"], how="left")
    .merge(offers[["user_id", "month", "category_id", "rate_pct"]], on=["user_id", "month", "category_id"], how="left")
)

df["spend"] = df["spend"].fillna(0.0)
df["s0"] = df["s0"].fillna(0.0)
df["rate_pct"] = df["rate_pct"].fillna(0).astype(int)
df["diff"] = df["spend"] - df["s0"]  # отклонение от обычных трат клиента

# 4. Считаем контрольную группу (rate_pct == 0) по каждой категории
control = (
    df[df["rate_pct"] == 0]
    .groupby("category_id", as_index=False)["diff"]
    .mean()
    .rename(columns={"diff": "control_diff"})
)

# 5. Считаем эффект для каждой пары (категория, ставка)
treated = (
    df[df["rate_pct"] > 0]
    .groupby(["category_id", "rate_pct"], as_index=False)
    .agg(
        n_obs=("diff", "count"),
        treated_diff=("diff", "mean"),
        mean_spend=("spend", "mean"),
        mean_s0=("s0", "mean"),
    )
)

effects = (
    treated
    .merge(control, on="category_id", how="left")
    .merge(eligible_cats, on="category_id", how="left")
)
effects["uplift_rub"] = effects["treated_diff"] - effects["control_diff"]
effects["low_sample"] = effects["n_obs"] < 30  # флаг малочисленных ячеек

# Сохраняем для Этапа 5 и для команды
effects.to_csv(DATA_DIR / "effects_overall.csv", sep=";", index=False)

print(f"Всего ячеек (категория x ставка): {len(effects)}")
print(f"Ячеек с малым числом наблюдений (n_obs < 30): {effects['low_sample'].sum()}")

print("\n--- Топ-10 комбинаций по приросту оборота (uplift_rub, руб./мес на клиента) ---")
cols = ["name", "rate_pct", "n_obs", "mean_s0", "mean_spend", "uplift_rub"]
print(effects.sort_values("uplift_rub", ascending=False)[cols].head(10).round(1).to_string(index=False))

print("\n--- Средний прирост оборота в зависимости от ставки (%) ---")
print(effects.groupby("rate_pct")[["n_obs", "uplift_rub"]].mean().round(1))