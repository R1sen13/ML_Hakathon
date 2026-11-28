import json
from pathlib import Path
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

p = Path(__file__).resolve()
BASE_DIR = next(parent for parent in p.parents if (parent / "shared").exists())
DATA_DIR = BASE_DIR / "shared"
DASH_DIR = DATA_DIR / "dash_data"
DASH_DIR.mkdir(exist_ok=True)

PROCESSED_DIR = BASE_DIR.parent / "data" / "processed"
agg = pd.read_parquet(PROCESSED_DIR / "agg.parquet")
cells = pd.read_pickle(PROCESSED_DIR / "cells.pkl")
users = pd.read_parquet(PROCESSED_DIR / "user_features.parquet")
cats = pd.read_csv(DATA_DIR / "categories.csv", sep=";")

# =========================================================
# 1. ВЫДЕЛЯЕМ КЛАССЫ ПОВЕДЕНИЯ ПО 2024 ГОДУ (без утечки!)
# =========================================================
agg24 = agg[agg["month"].str.startswith("2024-")]
monthly_u = agg24.groupby(["user_id", "month"], as_index=False)["spend"].sum()

# Полная сетка 12 месяцев 2024 для каждого клиента, чтобы видеть нулевые месяцы
months_24 = [f"2024-{m:02d}" for m in range(1, 13)]
u_grid = pd.MultiIndex.from_product([users["user_id"].unique(), months_24], names=["user_id", "month"]).to_frame(index=False)
u_m = u_grid.merge(monthly_u, on=["user_id", "month"], how="left").fillna({"spend": 0.0})

u_stats = u_m.groupby("user_id", as_index=False).agg(
    mean_m_spend=("spend", "mean"),
    std_m_spend=("spend", "std"),
    total_2024=("spend", "sum"),
)
u_stats["cv_spend"] = (u_stats["std_m_spend"] / u_stats["mean_m_spend"].replace(0, float("nan"))).fillna(0.0)

# Порог "хаотичных" (верхние 25% по разбросу трат среди активных клиентов)
q75 = u_stats.loc[u_stats["total_2024"] > 0, "cv_spend"].quantile(0.75)

def assign_class(row):
    if row["total_2024"] == 0:
        return "sleeping"   # спящие (s0 = 0)
    if row["cv_spend"] >= q75:
        return "volatile"   # хаотичные / непредсказуемые
    return "stable"         # стабильные

u_stats["behavior_class"] = u_stats.apply(assign_class, axis=1)
u_stats[["user_id", "behavior_class", "mean_m_spend", "cv_spend"]].to_csv(
    DATA_DIR / "behavior_classes.csv", sep=";", index=False
)
print("Распределение классов поведения:")
print(u_stats["behavior_class"].value_counts())

# =========================================================
# 2. ТОЧКИ ДЛЯ ГРАФИКОВ ДАШБОРДА (X и Y для Егора)
# =========================================================

# График 1: Сезонность по месяцам 2024 (общая и по классам)
m_class = agg24.merge(u_stats[["user_id", "behavior_class"]], on="user_id", how="left")
g1 = m_class.groupby(["behavior_class", "month"], as_index=False)["spend"].sum()
g1 = g1.rename(columns={"month": "x", "spend": "y"})
g1.to_json(DASH_DIR / "chart_monthly_spend.json", orient="records", force_ascii=False, indent=2)

# График 2: Топ-10 категорий (x: название, y_spend: оборот, y_count: число покупок)
g2 = (
    agg24.groupby("category_id", as_index=False)[["spend", "n_purchase"]].sum()
    .merge(cats[["category_id", "name", "eligible"]], on="category_id", how="left")
    .sort_values("spend", ascending=False).head(10)
    .rename(columns={"name": "x", "spend": "y_spend", "n_purchase": "y_count"})
)
g2.to_json(DASH_DIR / "chart_spend_by_category.json", orient="records", force_ascii=False, indent=2)

# График 3: Прибыль по категориям и ставкам ДЛЯ КАЖДОГО КЛАССА ПОВЕДЕНИЯ
eligible_cats = cats[cats["eligible"] == 1][["category_id", "name", "m_c", "r_max_pct"]]
df25 = (
    cells.loc[cells["category_id"].isin(eligible_cats["category_id"])]
    .merge(u_stats[["user_id", "behavior_class"]], on="user_id", validate="many_to_one")
    .rename(columns={"delta": "diff"})
)

ctrl = df25[df25["rate_pct"] == 0].groupby(["behavior_class", "category_id"], as_index=False)["diff"].mean().rename(columns={"diff": "ctrl_diff"})
trt = (
    df25[df25["rate_pct"] > 0]
    .groupby(["behavior_class", "category_id", "rate_pct"], as_index=False)
    .agg(n_obs=("diff", "count"), trt_diff=("diff", "mean"), mean_spend=("spend", "mean"), mean_s0=("s0", "mean"))
    .merge(ctrl, on=["behavior_class", "category_id"], how="left")
    .merge(eligible_cats, on="category_id", how="left")
)
trt["uplift_rub"] = trt["trt_diff"] - trt["ctrl_diff"]
trt["profit_per_client_month"] = trt["m_c"] * trt["uplift_rub"] - (trt["rate_pct"] / 100.0) * trt["mean_spend"]
trt["low_sample"] = trt["n_obs"] < 30
trt.to_csv(DATA_DIR / "effects_by_class.csv", sep=";", index=False)

best_cls = (
    trt.sort_values("profit_per_client_month", ascending=False)
    .drop_duplicates(["behavior_class", "category_id"])
    .rename(columns={"name": "x", "profit_per_client_month": "y"})
)
best_cls[["behavior_class", "category_id", "x", "y", "rate_pct", "n_obs", "low_sample"]].to_json(
    DASH_DIR / "chart_profit_by_category.json", orient="records", force_ascii=False, indent=2
)

# График 4: Сводка по классам поведения (для круговой/столбчатой диаграммы)
g4 = u_stats.groupby("behavior_class", as_index=False).agg(
    y_users=("user_id", "count"),
    y_mean_spend=("mean_m_spend", "mean"),
).rename(columns={"behavior_class": "x"})
g4.to_json(DASH_DIR / "chart_behavior_classes.json", orient="records", force_ascii=False, indent=2)

# График 5: Точки ROC-кривой (x: fpr, y: tpr)
ml_df = (
    cells.loc[cells["rate_pct"].gt(0)]
    .merge(cats[["category_id", "m_c"]], on="category_id", how="left")
    .merge(users[["user_id", "age_2024", "income_rub_year", "num_cards", "credit_score", "segment"]], on="user_id", how="left")
    .merge(u_stats[["user_id", "behavior_class", "cv_spend"]], on="user_id", how="left")
)
ml_df["spend"] = ml_df["spend"].fillna(0.0)
ml_df["s0"] = ml_df["s0"].fillna(0.0)
ml_df["target"] = (ml_df["spend"] > ml_df["s0"]).astype(int)
ml_df = pd.get_dummies(ml_df, columns=["segment", "behavior_class"], drop_first=True)
fcols = ["rate_pct", "s0", "m_c", "age_2024", "income_rub_year", "num_cards", "credit_score", "cv_spend"] + [
    c for c in ml_df.columns if c.startswith(("segment_", "behavior_class_"))
]
X = ml_df[fcols].fillna(0)
y = ml_df["target"]
tr, te = ml_df["month"] <= "2025-06", ml_df["month"] >= "2025-07"

rf = RandomForestClassifier(n_estimators=150, max_depth=8, random_state=42).fit(X[tr], y[tr])
lr = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(X[tr], y[tr])

roc_out = {}
for name, model in [("RandomForest", rf), ("LogisticRegression", lr)]:
    probs = model.predict_proba(X[te])[:, 1]
    fpr, tpr, _ = roc_curve(y[te], probs)
    roc_out[name] = {
        "auc": round(float(roc_auc_score(y[te], probs)), 4),
        "points": [{"x": round(float(a), 4), "y": round(float(b), 4)} for a, b in zip(fpr[::10], tpr[::10])]
    }
(DASH_DIR / "chart_roc_curve.json").write_text(json.dumps(roc_out, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"\nГотово! Все JSON-точки для дашборда сохранены в: {DASH_DIR}")