"""Build and verify the contest submission and dashboard tables."""

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from ml_model.backend_api.methods import get_chart_data
from ml_model.src.features import load_segments


ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"
MODEL = ROOT / "ml_model"
SHARED = MODEL / "shared"
RESULTS = MODEL / "results"
KEYS = ["segment_id", "category_id", "rate_pct"]
SUBMISSION_COLUMNS = ["user_id", "category_id", "rate_pct"]


def expand_offers(segments, chosen):
    if chosen[KEYS].isna().any().any() or chosen.duplicated(KEYS[:2]).any():
        raise ValueError("Expected one rate per selected segment and category.")
    if not chosen["segment_id"].isin(segments["segment_id"]).all():
        raise ValueError("An offer refers to an unknown segment.")

    expanded = segments.merge(chosen[KEYS], on="segment_id")
    clients_per_segment = segments.groupby("segment_id").size().rename("users")
    expected = chosen[KEYS].join(clients_per_segment, on="segment_id").set_index(KEYS)["users"]
    actual = expanded.groupby(KEYS).size()
    pd.testing.assert_series_equal(actual.sort_index(), expected.sort_index(), check_names=False)
    if expanded.duplicated(["user_id", "category_id"]).any():
        raise ValueError("A client has more than one offer in a category.")
    return expanded.sort_values(["user_id", "category_id"])


def quarterly_effects(effects, base, segments, categories, horizon):
    exposure = (
        base.merge(segments, on="user_id", validate="many_to_one")
        .groupby(KEYS[:2])["s0"].sum().rename("baseline_monthly_rub")
    )
    output = effects.join(exposure, on=KEYS[:2]).join(
        categories.set_index("category_id")[["name", "m_c"]], on="category_id",
    )
    output["baseline_monthly_rub"] = output["baseline_monthly_rub"].fillna(0.0)
    monthly_base = output["baseline_monthly_rub"]
    output["quarter_months"] = horizon
    output["estimated_uplift_rub_quarter"] = output["uplift_per_s0"] * monthly_base
    output["budget_cost_rub_quarter"] = output["cost_per_s0"] * monthly_base
    output["expected_cashback_rub_quarter"] = (
        output["budget_cost_rub_quarter"]
        + output["rate_pct"] / 100 * output["estimated_uplift_rub_quarter"]
    )
    output["estimated_profit_rub_quarter"] = output["profit_per_s0"] * monthly_base
    expected_profit = output["m_c"] * output["estimated_uplift_rub_quarter"] - output["expected_cashback_rub_quarter"]
    if not np.allclose(output["estimated_profit_rub_quarter"], expected_profit, atol=1e-7):
        raise ValueError("Effect estimates do not reconcile to category margin and cashback.")
    return output.sort_values(KEYS)


def build_delivery(output_dir):
    rules = json.loads((SHARED / "offer_rules.json").read_text(encoding="utf-8"))
    report = json.loads((PROCESSED / "preparation_report.json").read_text(encoding="utf-8"))
    horizon = rules["evaluation_horizon_months"]
    features = pd.read_parquet(PROCESSED / "user_features.parquet", columns=[
        "user_id", "has_history_2024", "mean_monthly_spend_2024", "income_rub_year",
    ])
    segments = load_segments(MODEL / "segments.csv", features["user_id"])
    profiles = segments.merge(features, on="user_id", validate="one_to_one")
    if not profiles.loc[~profiles["has_history_2024"], "segment_id"].eq(3).all():
        raise ValueError("Cold-start clients must have segment 3.")
    cells = pd.read_pickle(PROCESSED / "cells.pkl")
    labels = cells[["user_id", "segment_id"]].drop_duplicates().set_index("user_id")["segment_id"]
    official_labels = segments.set_index("user_id")["segment_id"]
    official_labels.index = official_labels.index.astype(labels.index.dtype)
    pd.testing.assert_series_equal(labels.sort_index(), official_labels.sort_index())

    base = pd.read_parquet(PROCESSED / "base2024.parquet")
    checker_s0 = float(base["s0"].sum())
    clean_s0 = report["clean_sum_s0"]
    budget_limit = checker_s0 * horizon * rules["budget_share_of_organic_spend"]
    if not math.isclose(checker_s0, report["checker_sum_s0"]) or not math.isclose(
        budget_limit, report["checker_budget_rub"]
    ):
        raise ValueError("The official baseline conflicts with the preparation report.")

    categories = pd.read_csv(SHARED / "categories.csv", sep=";")
    eligible = categories.loc[categories["eligible"].eq(1), "category_id"]
    analytic_s0 = (
        cells.loc[cells["category_id"].isin(eligible)]
        .drop_duplicates(["user_id", "category_id"])["s0"].sum()
    )
    if not math.isclose(analytic_s0, clean_s0):
        raise ValueError("The clean baseline in cells.pkl conflicts with the preparation report.")
    effects = quarterly_effects(pd.read_csv(RESULTS / "effects.csv"), base, segments, categories, horizon)
    chosen = pd.read_csv(RESULTS / "segment_offers.csv")
    expanded = expand_offers(segments, chosen)
    selected = chosen[KEYS].merge(effects, on=KEYS, how="left", validate="one_to_one")
    estimates = ["budget_cost_rub_quarter", "estimated_profit_rub_quarter"]
    if not np.isfinite(selected[estimates]).all().all():
        raise ValueError("A selected offer has no finite effect estimate.")
    if not np.allclose(selected[estimates], chosen[["portfolio_cost", "portfolio_profit"]], atol=1e-7):
        raise ValueError("Selected offers conflict with the published cost or profit estimates.")

    client_costs = expanded.merge(base, on=["user_id", "category_id"], how="left", validate="one_to_one")
    budget_spent = float((client_costs["s0"].fillna(0) * client_costs["rate_pct"] / 100 * horizon).sum())
    if not math.isclose(budget_spent, selected["budget_cost_rub_quarter"].sum(), abs_tol=1e-7):
        raise ValueError("The expanded submission cost differs from the segment-level cost.")

    stats = profiles.groupby("segment_id", as_index=False).agg(
        clients=("user_id", "size"),
        clients_with_history=("has_history_2024", "sum"),
        median_monthly_spend_2024_rub=("mean_monthly_spend_2024", "median"),
        median_annual_income_rub=("income_rub_year", "median"),
    )
    budget = {
        "quarter_months": horizon,
        "budget_limit_rub": budget_limit,
        "budget_spent_rub": budget_spent,
        "budget_remaining_rub": budget_limit - budget_spent,
        "budget_used_pct": budget_spent / budget_limit * 100,
        "estimated_uplift_rub_quarter": float(selected["estimated_uplift_rub_quarter"].sum()),
        "expected_cashback_rub_quarter": float(selected["expected_cashback_rub_quarter"].sum()),
        "estimated_profit_rub_quarter": float(selected["estimated_profit_rub_quarter"].sum()),
        "checker_sum_s0": checker_s0,
        "clean_sum_s0": clean_s0,
        "checker_minus_clean_sum_s0": checker_s0 - clean_s0,
        "clients": len(segments),
        "clients_with_offers": expanded["user_id"].nunique(),
        "selected_segment_offers": len(selected),
        "submission_rows": len(expanded),
    }
    chart_data = {
        "segment_stats": stats.to_dict("records"),
        "cashback_effects": effects.to_dict("records"),
        "segment_offers": selected.to_dict("records"),
        "budget": budget,
        **{chart_id: get_chart_data(chart_id)["points"] for chart_id in (
            "monthly_spend", "spend_by_category",
        )},
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir, prefix=".building-") as temporary:
        staging = Path(temporary)
        for name, frame in {
            "segments": segments.sort_values("user_id"),
            "segment_stats": stats,
            "effects": effects,
            "segment_offers": selected,
            "submission": expanded[SUBMISSION_COLUMNS],
        }.items():
            frame.to_csv(staging / f"{name}.csv", sep=";", index=False, lineterminator="\n")
        for name, value in {"budget_summary": budget, "chart_data": chart_data}.items():
            (staging / f"{name}.json").write_text(
                json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8"
            )
        subprocess.run(
            [sys.executable, "-X", "utf8", str(SHARED / "tests" / "check_submission.py"),
             str(staging / "submission.csv"), "--data", str(SHARED)],
            check=True,
        )
        for path in staging.iterdir():
            path.replace(output_dir / path.name)
    print(json.dumps(budget, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=MODEL / "delivery")
    build_delivery(parser.parse_args().output)
