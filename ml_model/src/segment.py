"""Cluster clients from the prepared 2024 feature table."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.metrics import silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


DROP_COLUMNS = {
    "user_id",             # identifier, not a client characteristic
    "segment",             # existing bank segment; avoid copying it into our clusters
    "birth_year",          # redundant with age_2024
    "birth_month",         # no meaningful behavioral distance
    "home_city",           # high-cardinality and typo-prone
    "region",              # geographic duplicates would dominate distance
    "has_history_2024",    # handled as a dedicated cold-start group below
}


def make_segments(features: pd.DataFrame, n_clusters: int = 4) -> tuple[pd.DataFrame, dict]:
    if "user_id" not in features:
        raise ValueError("user_features must contain user_id")
    if features["user_id"].isna().any() or features["user_id"].duplicated().any():
        raise ValueError("user_features must contain exactly one row per user_id")

    if "has_history_2024" not in features:
        raise ValueError("user_features must contain has_history_2024")
    has_history = features["has_history_2024"].fillna(False).astype(bool)
    historical = features.loc[has_history]
    if len(historical) <= n_clusters:
        raise ValueError("Not enough clients with 2024 history for clustering")

    # Reserve one label for clients without history; cluster the rest.
    behavioral_clusters = n_clusters - 1
    x = historical.drop(columns=[c for c in DROP_COLUMNS if c in historical.columns])
    numeric = x.select_dtypes(include=["number", "bool"]).columns.tolist()
    categorical = x.select_dtypes(include=["object", "string", "category"]).columns.tolist()
    if not numeric and not categorical:
        raise ValueError("No usable segmentation features found")

    transformers = []
    if numeric:
        numeric_pipeline = Pipeline([
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ])
        transformers.append(("numeric", numeric_pipeline, numeric))
    if categorical:
        categorical_pipeline = Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ])
        transformers.append(("categorical", categorical_pipeline, categorical))

    preprocess = ColumnTransformer(transformers, remainder="drop")
    matrix = preprocess.fit_transform(x)
    matrix = np.asarray(matrix, dtype=np.float64)
    if not np.isfinite(matrix).all():
        raise ValueError("Preprocessed features contain non-finite values")
    if not 2 <= behavioral_clusters < len(historical):
        raise ValueError("n_clusters must be at least 3 including the cold-start group")

    model = KMeans(n_clusters=behavioral_clusters, random_state=42, n_init=20)
    historical_labels = model.fit_predict(matrix)
    labels = np.full(len(features), behavioral_clusters, dtype=np.int64)
    labels[np.flatnonzero(has_history.to_numpy())] = historical_labels
    result = pd.DataFrame({"user_id": features["user_id"], "segment_id": labels})
    silhouette = silhouette_score(
        matrix, historical_labels,
        sample_size=min(1000, len(matrix)), random_state=42
    )
    summary = {
        "n_clients": len(result),
        "n_behavioral_clusters": behavioral_clusters,
        "cold_start_segment_id": behavioral_clusters,
        "n_cold_start_clients": int((~has_history).sum()),
        "n_numeric_features": len(numeric),
        "n_categorical_features": len(categorical),
        "silhouette": float(silhouette),
        "cluster_sizes": result["segment_id"].value_counts().sort_index().to_dict(),
    }
    return result, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--features", type=Path,
        default=Path("data/processed/user_features.parquet"),
    )
    parser.add_argument(
        "--output", type=Path,
        default=Path("ml_model/segments.csv"),
    )
    parser.add_argument("--clusters", type=int, default=4)
    args = parser.parse_args()

    features = pd.read_parquet(args.features)
    segments, summary = make_segments(features, args.clusters)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    segments.to_csv(args.output, sep=";", index=False)
    print(pd.Series(summary).to_json(indent=2, force_ascii=False))
    print(f"Saved {len(segments)} rows to {args.output}")


if __name__ == "__main__":
    main()
