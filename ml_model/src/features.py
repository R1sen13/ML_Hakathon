"""Build client features and campaign tables from monthly transactions."""

import numpy as np
import pandas as pd


MONTHLY_KEYS = ["user_id", "month", "category_id"]
BASE_KEYS = ["user_id", "category_id"]
CAMPAIGN_START = pd.Timestamp("2025-01-01")
END = pd.Timestamp("2025-10-01")


def build_features(users, categories, agg):
    users = users.drop(columns="age_at_window_end", errors="ignore").set_index("user_id")
    users["age_2024"] = 2024 - users["birth_year"]
    for column in users.select_dtypes(include=["string", "object"]):
        values = users[column].str.strip().str.casefold().str.replace(r"\s+", " ", regex=True)
        users[column] = values.mask(values.eq(""))
    users["gender"] = users["gender"].replace({"f": "female", "m": "male"})
    users["home_city"] = users["home_city"].replace({
        "спб": "санкт-петербург", "ростов на дону": "ростов-на-дону"
    })

    history = agg.reset_index()
    history = history[history["month"].str.startswith("2024-")]
    totals = history.groupby("user_id").agg(
        spend_2024=("spend", "sum"),
        refund_2024=("refund", "sum"),
        n_tx_2024=("n_tx", "sum"),
        n_purchases_2024=("n_purchase", "sum"),
    )
    totals["active_months_2024"] = history.loc[history["n_purchase"].gt(0)].groupby(
        "user_id"
    )["month"].nunique()
    totals = totals.reindex(users.index).fillna(0).astype({
        "n_tx_2024": "int64", "n_purchases_2024": "int64", "active_months_2024": "int64"
    })
    totals["has_history_2024"] = totals["n_tx_2024"].gt(0)
    totals["mean_monthly_spend_2024"] = totals["spend_2024"] / 12

    by_category = history.groupby(BASE_KEYS)["spend"].sum().unstack("category_id")
    by_category = by_category.reindex(index=users.index, columns=categories.index).fillna(0)
    shares = by_category.div(totals["spend_2024"].replace(0, np.nan), axis=0).fillna(0)
    shares.columns = [f"spend_share_{category_id}_2024" for category_id in shares.columns]
    return users.join(totals).join(shares).reset_index().sort_values("user_id")


def build_cells(users, categories, agg, offers, segments=None):
    months = pd.period_range(CAMPAIGN_START, END - pd.Timedelta(days=1), freq="M").astype(str)
    cells = pd.MultiIndex.from_product(
        [users["user_id"].sort_values(), months, categories.index.sort_values()],
        names=MONTHLY_KEYS,
    ).to_frame(index=False)

    offer_keys = pd.MultiIndex.from_frame(offers[MONTHLY_KEYS])
    if not offer_keys.isin(pd.MultiIndex.from_frame(cells[MONTHLY_KEYS])).all():
        raise ValueError("offers_log.csv has an unknown client, month or category")
    if offers["rate_pct"].isna().any():
        raise ValueError("offers_log.csv has a campaign row without a rate")

    monthly_spend = agg["spend"].reset_index()
    history = monthly_spend.loc[monthly_spend["month"].str.startswith("2024-")]
    baseline = history.groupby(BASE_KEYS)["spend"].sum().div(12).rename("s0")
    cells = cells.merge(monthly_spend, on=MONTHLY_KEYS, how="left", validate="one_to_one")
    cells = cells.merge(baseline, on=BASE_KEYS, how="left", validate="many_to_one")
    cells = cells.merge(offers, on=MONTHLY_KEYS, how="left", validate="one_to_one")
    cells[["spend", "s0"]] = cells[["spend", "s0"]].fillna(0)
    cells["rate_pct"] = cells["rate_pct"].fillna(0).astype("int64")
    cells["delta"] = cells["spend"] - cells["s0"]
    columns = ["user_id", "category_id", "month", "spend", "s0", "rate_pct", "delta"]
    if segments is not None:
        cells = cells.merge(segments, on="user_id", how="left", validate="many_to_one")
        columns.append("segment_id")
    return cells[columns]


def load_segments(path, user_ids):
    """Read the team's shared user-to-segment mapping and check client coverage."""
    segments = pd.read_csv(
        path, sep=";", usecols=["user_id", "segment_id"], dtype={"user_id": "Int64"}
    )
    if segments["user_id"].isna().any() or segments["user_id"].duplicated().any():
        raise ValueError("segments.csv must contain one row per user_id")
    if segments["segment_id"].astype("string").fillna("").str.strip().eq("").any():
        raise ValueError("segments.csv has clients without a segment_id")
    expected = pd.Index(user_ids)
    actual = pd.Index(segments["user_id"])
    missing = expected.difference(actual)
    unknown = actual.difference(expected)
    if len(missing) or len(unknown):
        raise ValueError(
            f"segments.csv differs from users.csv: {len(missing)} missing, "
            f"{len(unknown)} unknown user_id values"
        )
    return segments
