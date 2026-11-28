from pathlib import Path
import pandas as pd

p = Path(__file__).resolve()
REPO_ROOT = next(parent for parent in p.parents if (parent / "ml_model" / "shared").exists())
SHARED = REPO_ROOT / "ml_model" / "shared"
DELIVERY = REPO_ROOT / "ml_model" / "delivery"

# 1. Загружаем итоговые предложения и сегменты Афины
offers_final = pd.read_csv(DELIVERY / "segment_offers.csv", sep=";")
print("=== 1. ИТОГОВЫЕ ПРЕДЛОЖЕНИЯ (ml_model/delivery/segment_offers.csv) ===")
print(offers_final.to_string(index=False))

# Ищем файл с сегментами (в shared или delivery)
seg_candidates = [SHARED / "segments.csv", DELIVERY / "segments.csv"]
seg_path = next((f for f in seg_candidates if f.exists()), None)

agg24 = pd.read_csv(SHARED / "agg.csv", sep=";")
agg24 = agg24[agg24["month"].str.startswith("2024-") & (agg24["spend"] > 0)]
base24 = pd.read_csv(SHARED / "base2024.csv", sep=";")
cats = pd.read_csv(SHARED / "categories.csv", sep=";")
b_cls = pd.read_csv(SHARED / "behavior_classes.csv", sep=";")
eff_all = pd.read_csv(SHARED / "effects_overall.csv", sep=";")

if seg_path:
    segs = pd.read_csv(seg_path, sep=";")[["user_id", "segment_id"]]
    # Характеристики 4 итоговых сегментов Афины
    u_spend = agg24.groupby("user_id", as_index=False)["spend"].sum()
    u_df = (
        segs
        .merge(u_spend, on="user_id", how="left")
        .merge(b_cls[["user_id", "behavior_class", "cv_spend"]], on="user_id", how="left")
        .fillna({"spend": 0.0})
    )
    u_df["monthly_spend"] = u_df["spend"] / 12.0

    top_cats = (
        agg24.merge(segs, on="user_id", how="inner")
        .merge(cats[["category_id", "name"]], on="category_id", how="left")
        .groupby(["segment_id", "name"], as_index=False)["spend"].sum()
        .sort_values(["segment_id", "spend"], ascending=[True, False])
        .groupby("segment_id")["name"]
        .apply(lambda s: ", ".join(s.head(3)))
        .reset_index(name="top_3_categories")
    )

    seg_summary = (
        u_df.groupby("segment_id", as_index=False)
        .agg(
            n_clients=("user_id", "count"),
            mean_monthly_rub=("monthly_spend", "mean"),
            median_monthly_rub=("monthly_spend", "median"),
            volatile_pct=("behavior_class", lambda s: (s == "volatile").mean() * 100),
            sleeping_cnt=("behavior_class", lambda s: (s == "sleeping").sum()),
        )
        .merge(top_cats, on="segment_id", how="left")
    )
    print("\n=== 2. ХАРАКТЕРИСТИКИ 4 СЕГМЕНТОВ АФИНЫ ===")
    print(seg_summary.round(1).to_string(index=False))

    # Сверка экономики 3 предложений за квартал (по базе каждого сегмента)
    seg_base = base24.merge(segs, on="user_id", how="inner")
    seg_s0 = seg_base.groupby(["segment_id", "category_id"], as_index=False)["s0"].sum()
    seg_cnt = segs.groupby("segment_id", as_index=False)["user_id"].count().rename(columns={"user_id": "n_clients"})

    check = (
        offers_final
        .merge(cats[["category_id", "name", "eligible", "m_c", "r_max_pct"]], on="category_id", how="left")
        .merge(seg_s0, on=["segment_id", "category_id"], how="left")
        .merge(seg_cnt, on="segment_id", how="left")
        .merge(eff_all[["category_id", "rate_pct", "n_obs", "uplift_rub", "mean_spend"]], on=["category_id", "rate_pct"], how="left")
    )
    check["s0"] = check["s0"].fillna(0.0)
    check["budget_cost_3m"] = (check["rate_pct"] / 100.0) * 3.0 * check["s0"]
    check["est_uplift_3m"] = check["uplift_rub"] * 3.0 * check["n_clients"]
    check["est_bank_rev_3m"] = check["m_c"] * check["est_uplift_3m"]
    check["est_payout_3m"] = (check["rate_pct"] / 100.0) * check["mean_spend"] * 3.0 * check["n_clients"]
    check["est_net_profit_3m"] = check["est_bank_rev_3m"] - check["est_payout_3m"]

    print("\n=== 3. СВЕРКА ЭКОНОМИКИ ИТОГОВЫХ ПРЕДЛОЖЕНИЙ (ЗА КВАРТАЛ) ===")
    cols = ["segment_id", "name", "rate_pct", "n_clients", "n_obs", "budget_cost_3m", "est_uplift_3m", "est_bank_rev_3m", "est_payout_3m", "est_net_profit_3m"]
    print(check[cols].round(2).to_string(index=False))
    print(f"\nИтого стоимость бюджета: {check['budget_cost_3m'].sum():,.2f} руб. (лимит чекера: 383,128.15 руб.)")
    print(f"Итого чистая прибыль за квартал: {check['est_net_profit_3m'].sum():,.2f} руб.")
else:
    print("\n[INFO] segments.csv не найден ни в shared/, ни в delivery/ — проверь, куда Афина его положила.")