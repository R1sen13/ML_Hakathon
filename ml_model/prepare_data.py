"""Prepare transaction, feature and campaign tables for the hackathon."""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq


TRANSACTION_DTYPES = {
    "tx_id": "Int64",
    "user_id": "Int64",
    "card_index": "Int64",
    "ts": "string",
    "amount_rub": "float64",
    "cashback_rub": "float64",
    "channel": "string",
    "merchant_id": "Int64",
    "mcc": "Int64",
    "category_id": "Int64",
    "merchant_city": "string",
    "region": "string",
    "error": "string",
}
MONTHLY_KEYS = ["user_id", "month", "category_id"]
BASE_KEYS = ["user_id", "category_id"]
START = pd.Timestamp("2024-01-01")
CAMPAIGN_START = pd.Timestamp("2025-01-01")
END = pd.Timestamp("2025-10-01")


def clean_transactions(raw, user_ids, category_ids, seen, counts):
    """Keep the first usable record per transaction ID, including across chunks."""
    timestamps = pd.to_datetime(raw["ts"], format="%Y-%m-%d %H:%M", errors="coerce")
    issues = {
        "operation_error": raw["error"].fillna("").str.strip().ne(""),
        "invalid_timestamp_or_period": ~timestamps.between(START, END, inclusive="left"),
        "invalid_amount": ~np.isfinite(raw["amount_rub"]),
        "missing_transaction_id": raw["tx_id"].isna(),
        "unknown_user": ~raw["user_id"].isin(user_ids),
        "unknown_category": ~raw["category_id"].isin(category_ids),
    }
    rejected = pd.Series(False, index=raw.index)
    for reason, affected in issues.items():
        counts[reason] += int((affected & ~rejected).sum())
        rejected |= affected

    usable = raw.loc[~rejected].copy()
    usable = usable.loc[~usable["tx_id"].isin(seen)].drop_duplicates("tx_id")
    counts["duplicate_transaction_id"] += int((~rejected).sum()) - len(usable)
    seen.update(usable["tx_id"])
    usable["ts"] = timestamps.loc[usable.index]
    usable["month"] = usable["ts"].dt.strftime("%Y-%m").astype("string")
    counts["kept_rows"] += len(usable)
    return usable


def aggregate_transactions(clean):
    amounts = clean["amount_rub"]
    return clean.assign(
        spend=amounts.clip(lower=0),
        refund=(-amounts).clip(lower=0),
        n_purchase=amounts.gt(0).astype("int64"),
        n_refund=amounts.lt(0).astype("int64"),
    ).groupby(MONTHLY_KEYS, sort=False).agg(
        n_tx=("tx_id", "size"),
        n_purchase=("n_purchase", "sum"),
        n_refund=("n_refund", "sum"),
        spend=("spend", "sum"),
        refund=("refund", "sum"),
    )


def checker_base(raw, eligible):
    # Match the official checker, which uses positive raw amounts.
    eligible_purchases = raw.loc[
        raw["ts"].lt("2025-01-01")
        & raw["amount_rub"].gt(0)
        & raw["category_id"].isin(eligible)
    ]
    return eligible_purchases.groupby(BASE_KEYS)["amount_rub"].sum()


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


def prepare_data(raw_dir, output_dir, chunksize, segments_path=None):
    users = pd.read_csv(raw_dir / "users.csv", sep=";", dtype={"gender": "string", "home_city": "string"})
    categories = pd.read_csv(raw_dir / "categories.csv", sep=";").set_index("category_id")
    offers = pd.read_csv(
        raw_dir / "offers_log.csv", sep=";", usecols=[*MONTHLY_KEYS, "rate_pct"],
        dtype={"month": "string", "rate_pct": "Int64"},
    )
    rules = json.loads((raw_dir / "offer_rules.json").read_text(encoding="utf-8"))
    eligible = categories.index[categories["eligible"].eq(1)]
    if users["user_id"].isna().any() or users["user_id"].duplicated().any():
        raise ValueError("users.csv must contain one row per user_id")
    segments = None if segments_path is None else load_segments(segments_path, users["user_id"])

    output_dir.mkdir(parents=True, exist_ok=True)
    counts = Counter(input_rows=0, kept_rows=0)
    seen = set()
    monthly_parts = []
    base_parts = []
    with TemporaryDirectory(dir=output_dir, prefix=".preparing-") as temp:
        staging = Path(temp)
        transactions_path = staging / "transactions_clean.parquet"
        with pd.read_csv(
            raw_dir / "transactions.csv", sep=";", dtype=TRANSACTION_DTYPES, chunksize=chunksize
        ) as reader:
            writer = None
            try:
                for raw in reader:
                    counts["input_rows"] += len(raw)
                    base_parts.append(checker_base(raw, eligible))
                    clean = clean_transactions(raw, users["user_id"], categories.index, seen, counts)
                    table = pa.Table.from_pandas(clean, preserve_index=False)
                    if writer is None:
                        writer = pq.ParquetWriter(transactions_path, table.schema, compression="zstd")
                    if not clean.empty:
                        writer.write_table(table)
                    monthly_parts.append(aggregate_transactions(clean))
            finally:
                if writer is not None:
                    writer.close()

        if counts["kept_rows"] == 0:
            raise ValueError("transactions.csv has no usable transactions")
        agg = pd.concat(monthly_parts).groupby(level=MONTHLY_KEYS).sum()
        base = pd.concat(base_parts).groupby(level=BASE_KEYS).sum().div(12).rename("s0")
        features = build_features(users, categories, agg)
        cells = build_cells(users, categories, agg, offers, segments)

        clean_base = agg.reset_index()
        clean_base = clean_base.loc[
            clean_base["month"].str.startswith("2024-") & clean_base["category_id"].isin(eligible), "spend"
        ].sum() / 12
        report = {
            "transactions": dict(counts),
            "monthly_rows": len(agg),
            "baseline_rows": len(base),
            "feature_rows": len(features),
            "campaign_cells": len(cells),
            "cells_include_segment_id": segments is not None,
            "users_without_2024_history": int((~features["has_history_2024"]).sum()),
            "checker_sum_s0": float(base.sum()),
            "clean_sum_s0": float(clean_base),
            "checker_budget_rub": float(
                base.sum() * rules["evaluation_horizon_months"] * rules["budget_share_of_organic_spend"]
            ),
        }
        agg.reset_index().to_parquet(staging / "agg.parquet", index=False)
        base.reset_index().to_parquet(staging / "base2024.parquet", index=False)
        features.to_parquet(staging / "user_features.parquet", index=False)
        cells.to_pickle(staging / "cells.pkl")
        report_path = staging / "preparation_report.json"
        report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        for path in sorted(staging.iterdir()):
            if path == report_path:
                continue
            path.replace(output_dir / path.name)
        report_path.replace(output_dir / report_path.name)

    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--chunksize", type=int, default=200_000)
    parser.add_argument(
        "--segments", type=Path,
        help="shared user_id;segment_id CSV used to add segment_id to cells.pkl",
    )
    args = parser.parse_args()
    if args.chunksize <= 0:
        parser.error("--chunksize must be positive")
    report = prepare_data(args.raw_dir, args.output_dir, args.chunksize, args.segments)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
