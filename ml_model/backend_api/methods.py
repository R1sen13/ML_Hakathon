"""ML helpers for the dashboard.

Import from the repository root as `ml_model.backend_api.methods`.
Load the project's Git LFS data before calling these methods. The input
tables are cached per process, so restart the backend after replacing them.
"""

import json
import re
from collections.abc import Sequence
from functools import cache
from pathlib import Path

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[2]
SHARED_DIR = REPO_ROOT / "ml_model" / "shared"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
DELIVERY_DIR = REPO_ROOT / "ml_model" / "delivery"
HISTORY_YEAR = 2024
MONTH_PATTERN = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")


@cache
def _offer_data():
    categories = pd.read_csv(SHARED_DIR / "categories.csv", sep=";", index_col="category_id")
    rules = json.loads((SHARED_DIR / "offer_rules.json").read_text(encoding="utf-8"))
    return categories, rules


@cache
def _monthly_data():
    return pd.read_parquet(
        PROCESSED_DIR / "agg.parquet",
        columns=["user_id", "month", "category_id", "spend", "n_purchase"],
    )


@cache
def _user_ids():
    return pd.read_parquet(PROCESSED_DIR / "user_features.parquet", columns=["user_id"])


def get_categories() -> list[dict]:
    """Return all transaction categories and their permitted cashback rates."""
    categories, rules = _offer_data()
    return [
        {
            "category_id": int(category.Index),
            "name": category.name,
            "cashback_eligible": bool(category.eligible),
            "rates_pct": [
                rate for rate in rules["rate_grid_pct"]
                if category.eligible and rate <= category.r_max_pct
            ],
        }
        for category in categories.sort_index().itertuples()
    ]


@cache
def get_overview_metrics() -> dict:
    """Return source-backed metrics for the dashboard overview cards."""
    users = pd.read_csv(SHARED_DIR / "users.csv", sep=None, engine="python")
    categories = pd.read_csv(SHARED_DIR / "categories.csv", sep=None, engine="python")
    effects = pd.read_csv(SHARED_DIR / "effects_overall.csv", sep=None, engine="python")
    rules = _offer_data()[1]

    preparation_report_path = REPO_ROOT / "data" / "processed" / "preparation_report.json"
    preparation_report = {}
    if preparation_report_path.exists():
        preparation_report = json.loads(preparation_report_path.read_text(encoding="utf-8"))

    eligible_count = int(categories["eligible"].eq(1).sum()) if "eligible" in categories else None
    budget_share = float(rules["budget_share_of_organic_spend"])
    delivery_summary_path = DELIVERY_DIR / "budget_summary.json"
    delivery_summary = {}
    if delivery_summary_path.exists():
        delivery_summary = json.loads(delivery_summary_path.read_text(encoding="utf-8"))

    segment_stats_path = DELIVERY_DIR / "segment_stats.csv"
    segments_total = None
    if segment_stats_path.exists():
        segments_total = int(len(pd.read_csv(segment_stats_path, sep=None, engine="python")))

    return {
        "clients_total": int(len(users)),
        "segments_total": segments_total,
        "categories_total": int(len(categories)),
        "eligible_categories_total": eligible_count,
        "effects_scenarios_total": int(len(effects)),
        "budget_share_pct": budget_share * 100,
        "budget_limit_rub": preparation_report.get("checker_budget_rub"),
        "budget_spent_rub": delivery_summary.get("budget_spent_rub"),
        "budget_used_pct": delivery_summary.get("budget_used_pct"),
        "estimated_profit_rub": delivery_summary.get("estimated_profit_rub_quarter"),
        "max_categories_per_client_month": int(rules["max_categories_per_client_month"]),
        "rate_grid_pct": rules["rate_grid_pct"],
    }


def get_segments() -> list[dict]:
    """Return published segment profiles for the dashboard."""
    return pd.read_csv(DELIVERY_DIR / "segment_stats.csv", sep=None, engine="python").to_dict("records")


def get_recommendations() -> list[dict]:
    """Return the selected segment offers from the published delivery."""
    return pd.read_csv(DELIVERY_DIR / "segment_offers.csv", sep=None, engine="python").to_dict("records")


def get_effects(
    segment_id: int | None = None,
    category_id: int | None = None,
    rate_pct: int | None = None,
) -> list[dict]:
    """Return published effect estimates with optional dashboard filters."""
    effects = pd.read_csv(DELIVERY_DIR / "effects.csv", sep=None, engine="python")
    if segment_id is not None:
        effects = effects.loc[effects["segment_id"].eq(segment_id)]
    if category_id is not None:
        effects = effects.loc[effects["category_id"].eq(category_id)]
    if rate_pct is not None:
        effects = effects.loc[effects["rate_pct"].eq(rate_pct)]
    return effects.to_dict("records")


@cache
def _forecast_table():
    categories, rules = _offer_data()
    eligible = categories.loc[categories["eligible"].eq(1), ["m_c", "r_max_pct"]]
    # Use the trusted campaign artifact from this repository.
    cells = pd.read_pickle(PROCESSED_DIR / "cells.pkl")
    control = (
        cells.loc[cells["rate_pct"].eq(0)]
        .groupby("category_id")["delta"].mean()
        .rename("control_delta")
    )
    treated = (
        cells.loc[cells["rate_pct"].isin(rules["rate_grid_pct"])]
        .groupby(["category_id", "rate_pct"])
        .agg(n_obs=("delta", "size"), treated_delta=("delta", "mean"), spend=("spend", "mean"))
        .join(control, on="category_id", how="inner")
        .join(eligible, on="category_id", how="inner")
    )
    rates = treated.index.get_level_values("rate_pct")
    treated = treated.loc[rates <= treated["r_max_pct"]].copy()
    rates = treated.index.get_level_values("rate_pct")

    horizon = rules["evaluation_horizon_months"]
    treated["uplift_rub_per_client"] = (treated["treated_delta"] - treated["control_delta"]) * horizon
    treated["cashback_rub_per_client"] = treated["spend"] * (rates / 100) * horizon
    treated["profit_rub_per_client"] = (
        treated["m_c"] * treated["uplift_rub_per_client"] - treated["cashback_rub_per_client"]
    )
    return treated[["n_obs", "uplift_rub_per_client", "cashback_rub_per_client", "profit_rub_per_client"]]


def predict_cashback(category_id: int, rate_pct: int) -> dict:
    """Estimate uplift, cashback and profit per client over the campaign horizon.

    Historical campaigns are compared with client-months without offers in
    the same category. Raise ValueError for an invalid category or rate and
    LookupError if a valid scenario has no estimate.
    """
    categories, rules = _offer_data()
    if category_id not in categories.index or not categories.at[category_id, "eligible"]:
        raise ValueError("The category does not support cashback.")
    if rate_pct not in rules["rate_grid_pct"] or rate_pct > categories.at[category_id, "r_max_pct"]:
        raise ValueError("The cashback rate is not allowed for this category.")

    forecasts = _forecast_table()
    key = (category_id, rate_pct)
    if key not in forecasts.index:
        raise LookupError("There is no campaign estimate for this category and rate.")
    row = forecasts.loc[key]
    return {
        "category_id": int(category_id),
        "rate_pct": int(rate_pct),
        "horizon_months": rules["evaluation_horizon_months"],
        "uplift_rub_per_client": float(row["uplift_rub_per_client"]),
        "cashback_rub_per_client": float(row["cashback_rub_per_client"]),
        "profit_rub_per_client": float(row["profit_rub_per_client"]),
        "n_obs": int(row["n_obs"]),
        "low_sample": bool(row["n_obs"] < 30),
    }


def get_chart_data(chart_id: str) -> dict:
    """Return points for monthly_spend, spend_by_category, or profit_by_category."""
    if chart_id == "profit_by_category":
        categories, rules = _offer_data()
        points = (
            _forecast_table().reset_index()
            .sort_values(["profit_rub_per_client", "rate_pct"], ascending=[False, True])
            .drop_duplicates("category_id")
            .join(categories["name"], on="category_id")
        )
        points["profit_rub_per_client_month"] = (
            points["profit_rub_per_client"] / rules["evaluation_horizon_months"]
        )
        points = points[["category_id", "name", "rate_pct", "profit_rub_per_client_month"]]
    elif chart_id in {"monthly_spend", "spend_by_category"}:
        monthly = _monthly_data()
        history = monthly.loc[monthly["month"].str.startswith(f"{HISTORY_YEAR}-")]
        if chart_id == "monthly_spend":
            months = pd.period_range(f"{HISTORY_YEAR}-01", periods=12, freq="M").astype(str)
            points = (
                history.groupby("month")["spend"].sum()
                .reindex(months, fill_value=0)
                .rename_axis("month").reset_index(name="spend_rub")
            )
        else:
            categories, _ = _offer_data()
            points = (
                history.groupby("category_id")
                .agg(spend_rub=("spend", "sum"), n_purchases=("n_purchase", "sum"))
                .nlargest(10, "spend_rub")
                .join(categories["name"]).reset_index()
            )
    else:
        raise ValueError(f"Unknown chart: {chart_id}")

    return {"chart_id": chart_id, "points": points.to_dict("records")}


def get_users(
    category_ids: Sequence[int] | None = None,
    period: tuple[str, str] | None = None,
    limit: int | None = 50,
    offset: int = 0,
) -> dict:
    """List clients and their purchase totals, ordered by user_id.

    Categories match any selected ID. The period is an inclusive pair of
    YYYY-MM strings. With filters, a client needs at least one matching
    purchase. Without filters, include all clients. Use limit=None for export.
    """
    if offset < 0 or (limit is not None and limit < 0):
        raise ValueError("limit and offset must be non-negative.")

    selected = set(category_ids) if category_ids is not None else set()
    monthly = _monthly_data()
    matches = monthly["n_purchase"].gt(0)
    if selected:
        categories, _ = _offer_data()
        if not selected.issubset(categories.index):
            raise ValueError("Unknown transaction category in category_ids.")
        matches &= monthly["category_id"].isin(selected)
    if period is not None:
        if len(period) != 2 or not all(MONTH_PATTERN.fullmatch(month) for month in period):
            raise ValueError("period must be a pair of YYYY-MM strings.")
        start, end = period
        if start > end:
            raise ValueError("The period start must not follow its end.")
        matches &= monthly["month"].between(start, end)

    users = (
        monthly.loc[matches].groupby("user_id", as_index=False)
        .agg(spend_rub=("spend", "sum"))
    )
    if not selected and period is None:
        users = _user_ids().merge(users, on="user_id", how="left").fillna({"spend_rub": 0.0})
    end_offset = None if limit is None else offset + limit
    items = users.sort_values("user_id").iloc[offset:end_offset]
    return {"total": len(users), "items": items.to_dict("records")}


def optimize_offers(budget_rub: float) -> dict:
    """Reserved for the campaign optimizer once it is available."""
    raise NotImplementedError("The campaign optimizer has not been connected yet.")
