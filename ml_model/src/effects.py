"""Estimate category and segment cashback response and write effects.csv."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


RATE_GRID = (1, 2, 3, 5, 7, 10)
SHRINKAGE_STRENGTH = 100
HORIZON_MONTHS = 3
REQUIRED_CELLS = {"user_id", "category_id", "month", "spend", "s0", "rate_pct"}


def estimate_beta(group: pd.DataFrame) -> float:
    """OLS slope with a separate intercept for every calendar month."""
    x = group["rate_pct"].to_numpy(dtype=float) * group["s0"].to_numpy(dtype=float)
    y = group["delta"].to_numpy(dtype=float)
    months = group["month"].to_numpy()
    x_centered = x.copy()
    y_centered = y.copy()
    for month in pd.unique(months):
        mask = months == month
        x_centered[mask] -= x[mask].mean()
        y_centered[mask] -= y[mask].mean()
    denominator = float(x_centered @ x_centered)
    if denominator <= 0:
        return float("nan")
    return float(x_centered @ y_centered / denominator)


def fit_effects(cells: pd.DataFrame, categories: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing = REQUIRED_CELLS - set(cells.columns)
    if missing:
        raise ValueError(f"cells.pkl is missing columns: {sorted(missing)}")
    if cells[["user_id", "category_id", "month"]].duplicated().any():
        raise ValueError("cells.pkl must have one row per user_id/category_id/month")

    category_table = categories.set_index("category_id")
    eligible_ids = category_table.index[category_table["eligible"].eq(1)]
    cells = cells.loc[cells["category_id"].isin(eligible_ids)].copy()
    cells["delta"] = cells["spend"] - cells["s0"]
    if cells[["spend", "s0", "rate_pct", "delta"]].isna().any().any():
        raise ValueError("cells.pkl has missing spend, s0, or rate_pct values")

    category_beta = {
        int(category_id): estimate_beta(group)
        for category_id, group in cells.groupby("category_id", sort=True)
    }

    beta_rows = []
    if "segment_id" not in cells.columns or cells["segment_id"].isna().any():
        raise ValueError("cells must have segment_id for every user")
    for (segment_id, category_id), group in cells.groupby(
        ["segment_id", "category_id"], sort=True,
    ):
        if pd.isna(segment_id):
            raise ValueError("some users in cells.pkl have no segment_id")
        beta_segment = estimate_beta(group)
        beta_cat = category_beta[int(category_id)]
        offered = group["rate_pct"].gt(0)
        n_offers = int(offered.sum())
        n_informative_offers = int((offered & group["s0"].gt(0)).sum())
        weight = n_offers / (n_offers + SHRINKAGE_STRENGTH)
        if not np.isfinite(beta_cat):
            raise ValueError(f"no estimable category beta for category_id={category_id}")
        if not np.isfinite(beta_segment):
            beta_final = beta_cat
        else:
            beta_final = weight * beta_segment + (1 - weight) * beta_cat
        reliability = (
            "high" if n_informative_offers >= 100
            else "medium" if n_informative_offers >= 30
            else "low"
        )
        beta_rows.append({
            "segment_id": int(segment_id),
            "category_id": int(category_id),
            "beta": beta_final,
            "beta_segment_raw": beta_segment,
            "beta_category": beta_cat,
            "n_offers": n_offers,
            "n_informative_offers": n_informative_offers,
            "shrinkage_weight": weight,
            "reliability": reliability,
        })

    beta_table = pd.DataFrame(beta_rows)
    output = []
    for row in beta_rows:
        category_id = row["category_id"]
        if category_id not in category_table.index:
            raise ValueError(f"unknown category_id={category_id} in categories.csv")
        category = category_table.loc[category_id]
        if int(category["eligible"]) != 1:
            continue
        beta = row["beta"]
        for rate_pct in RATE_GRID:
            if rate_pct > int(category["r_max_pct"]):
                continue
            monthly_uplift_per_s0 = beta * rate_pct
            uplift_per_s0 = HORIZON_MONTHS * monthly_uplift_per_s0
            # Nominal campaign cost, matching the official budget rule.
            cost_per_s0 = HORIZON_MONTHS * rate_pct / 100
            # Cashback on both baseline and incremental purchases over 3 months.
            actual_cashback_per_s0 = cost_per_s0 * (1 + monthly_uplift_per_s0)
            profit_per_s0 = float(category["m_c"]) * uplift_per_s0 - actual_cashback_per_s0
            output.append({
                "segment_id": row["segment_id"],
                "category_id": category_id,
                "rate_pct": rate_pct,
                "beta": beta,
                "uplift_per_s0": uplift_per_s0,
                "profit_per_s0": profit_per_s0,
                "cost_per_s0": cost_per_s0,
                "n_offers": row["n_offers"],
                "n_informative_offers": row["n_informative_offers"],
                "reliability": row["reliability"],
            })

    return pd.DataFrame(output), beta_table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cells", type=Path, default=Path("data/processed/cells.pkl"))
    parser.add_argument("--segments", type=Path, default=Path("ml_model/segments.csv"))
    parser.add_argument("--categories", type=Path, default=Path("ml_model/shared/categories.csv"))
    parser.add_argument("--output", type=Path, default=Path("ml_model/results/effects.csv"))
    parser.add_argument("--betas-output", type=Path, default=Path("ml_model/results/betas.csv"))
    args = parser.parse_args()

    cells = pd.read_pickle(args.cells)
    segments = pd.read_csv(args.segments, sep=";")
    if segments["user_id"].duplicated().any() or segments["user_id"].isna().any():
        raise ValueError("segments.csv must contain exactly one row per user_id")
    if segments["segment_id"].isna().any():
        raise ValueError("segments.csv has missing segment_id")
    if "segment_id" in cells.columns:
        cells = cells.drop(columns="segment_id")
    cells = cells.merge(segments, on="user_id", how="left", validate="many_to_one")
    categories = pd.read_csv(args.categories, sep=";")
    effects, betas = fit_effects(cells, categories)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    effects.to_csv(args.output, index=False)
    betas.to_csv(args.betas_output, index=False)
    print(f"Saved {len(effects)} rate rows to {args.output}")
    print(f"Saved {len(betas)} beta rows to {args.betas_output}")


if __name__ == "__main__":
    main()
