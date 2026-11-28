"""Greedy segment-level offer selection under the official budget rule."""

import argparse
import json
from pathlib import Path

import pandas as pd


def choose_offers(effects: pd.DataFrame, base: pd.DataFrame, segments: pd.DataFrame,
                  budget: float, max_categories: int = 3) -> tuple[pd.DataFrame, dict]:
    base = base.merge(segments, on="user_id", how="left", validate="many_to_one")
    if base["segment_id"].isna().any():
        raise ValueError("some baseline users have no segment_id")
    exposure = base.groupby(["segment_id", "category_id"], as_index=False).s0.sum()
    options = effects.merge(exposure, on=["segment_id", "category_id"], how="left")
    options["s0"] = options["s0"].fillna(0.0)
    options["portfolio_cost"] = options["cost_per_s0"] * options["s0"]
    options["portfolio_profit"] = options["profit_per_s0"] * options["s0"]

    # Low-support effects and zero-exposure options are not used for recommendations.
    options = options.loc[
        options["reliability"].isin(["medium", "high"])
        & options["portfolio_profit"].gt(0)
        & options["portfolio_cost"].gt(0)
    ].copy()
    options["profit_per_cost"] = options["portfolio_profit"] / options["portfolio_cost"]
    options = options.sort_values(
        ["profit_per_cost", "portfolio_profit"], ascending=False
    )

    chosen = []
    used_pairs = set()
    categories_per_segment = {}
    spent = 0.0
    for row in options.to_dict("records"):
        pair = (int(row["segment_id"]), int(row["category_id"]))
        if pair in used_pairs:
            continue
        if categories_per_segment.get(pair[0], 0) >= max_categories:
            continue
        if spent + row["portfolio_cost"] > budget + 1e-8:
            continue
        chosen.append(row)
        used_pairs.add(pair)
        categories_per_segment[pair[0]] = categories_per_segment.get(pair[0], 0) + 1
        spent += row["portfolio_cost"]

    selected = pd.DataFrame(chosen)
    if selected.empty:
        selected = pd.DataFrame(columns=[
            "segment_id", "category_id", "rate_pct", "beta", "uplift_per_s0",
            "profit_per_s0", "cost_per_s0", "n_offers", "n_informative_offers",
            "reliability", "s0", "portfolio_cost", "portfolio_profit",
        ])
    summary = {
        "n_selected": len(selected),
        "budget_limit": float(budget),
        "budget_used": float(selected["portfolio_cost"].sum()),
        "predicted_profit": float(selected["portfolio_profit"].sum()),
        "categories_per_segment": {
            str(k): int(v) for k, v in categories_per_segment.items()
        },
    }
    return selected, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--effects", type=Path, default=Path("ml_model/results/effects.csv"))
    parser.add_argument("--segments", type=Path, default=Path("ml_model/segments.csv"))
    parser.add_argument("--base", type=Path, default=Path("data/processed/base2024.parquet"))
    parser.add_argument("--rules", type=Path, default=Path("ml_model/shared/offer_rules.json"))
    parser.add_argument("--output", type=Path, default=Path("ml_model/results/segment_offers.csv"))
    args = parser.parse_args()

    rules = json.loads(args.rules.read_text(encoding="utf-8"))
    base = pd.read_parquet(args.base)
    budget = (
        float(base["s0"].sum())
        * rules["evaluation_horizon_months"]
        * rules["budget_share_of_organic_spend"]
    )
    selected, summary = choose_offers(
        pd.read_csv(args.effects),
        base,
        pd.read_csv(args.segments, sep=";"),
        budget,
        rules["max_categories_per_client_month"],
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    selected.to_csv(args.output, index=False)
    summary_path = args.output.with_name("optimization_summary.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
