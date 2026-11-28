"""Time-split validation of cashback uplift estimates."""

from pathlib import Path

import numpy as np
import pandas as pd

from effects import estimate_beta


TRAIN_LAST_MONTH = "2025-06"
SHRINKAGE_STRENGTH = 100


def main():
    cells = pd.read_pickle("data/processed/cells.pkl")
    segments = pd.read_csv("ml_model/segments.csv", sep=";")
    if "segment_id" in cells.columns:
        cells = cells.drop(columns="segment_id")
    cells = cells.merge(segments, on="user_id", how="left", validate="many_to_one")
    if cells["segment_id"].isna().any():
        raise ValueError("Some campaign clients have no segment assignment.")
    cells["delta"] = cells["spend"] - cells["s0"]

    train = cells.loc[cells["month"] <= TRAIN_LAST_MONTH]
    holdout = cells.loc[cells["month"] > TRAIN_LAST_MONTH].copy()
    eligible = pd.read_csv("ml_model/shared/categories.csv", sep=";")
    eligible = set(eligible.loc[eligible["eligible"].eq(1), "category_id"])
    train = train.loc[train["category_id"].isin(eligible)]
    holdout = holdout.loc[holdout["category_id"].isin(eligible)]

    category_beta = {
        int(cid): estimate_beta(group)
        for cid, group in train.groupby("category_id")
    }
    rows = []
    for (sid, cid), group in train.groupby(["segment_id", "category_id"]):
        beta_raw = estimate_beta(group)
        n_offers = int(group["rate_pct"].gt(0).sum())
        w = n_offers / (n_offers + SHRINKAGE_STRENGTH)
        beta_cat = category_beta[int(cid)]
        beta = w * beta_raw + (1 - w) * beta_cat if np.isfinite(beta_raw) else beta_cat
        rows.append({"segment_id": sid, "category_id": cid, "beta": beta})
    betas = pd.DataFrame(rows)

    controls = holdout.loc[holdout["rate_pct"].eq(0)]
    month_baseline = controls.groupby(["category_id", "month"])["delta"].mean()
    treated = holdout.loc[holdout["rate_pct"].gt(0)].merge(
        betas, on=["segment_id", "category_id"], how="left", validate="many_to_one"
    )
    treated["control_delta"] = [
        month_baseline.get((cid, month), np.nan)
        for cid, month in zip(treated["category_id"], treated["month"])
    ]
    treated = treated.dropna(subset=["beta", "control_delta"])
    treated["predicted_uplift"] = treated["beta"] * treated["rate_pct"] * treated["s0"]
    treated["observed_uplift"] = treated["delta"] - treated["control_delta"]

    grouped = treated.groupby(["category_id", "month"], as_index=False).agg(
        predicted_uplift=("predicted_uplift", "sum"),
        observed_uplift=("observed_uplift", "sum"),
        n_offers=("rate_pct", "size"),
    )
    correlation = grouped[["predicted_uplift", "observed_uplift"]].corr().iloc[0, 1]
    mae = (grouped["predicted_uplift"] - grouped["observed_uplift"]).abs().mean()
    print(f"train months: 2025-01..{TRAIN_LAST_MONTH}")
    print("holdout months: 2025-07..2025-09")
    print(f"treated cells evaluated: {len(treated):,}")
    print(f"predicted aggregate uplift: {grouped['predicted_uplift'].sum():,.0f} RUB")
    print(f"observed aggregate uplift vs same-month controls: {grouped['observed_uplift'].sum():,.0f} RUB")
    print(f"correlation across category-month groups: {correlation:.3f}")
    print(f"MAE per category-month group: {mae:,.0f} RUB")
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    grouped.to_csv("ml_model/results/effect_holdout.csv", index=False)
    print("Saved ml_model/results/effect_holdout.csv")


if __name__ == "__main__":
    main()
