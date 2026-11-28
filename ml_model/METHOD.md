# ML cashback method

## Pipeline

1. `src/segment.py` clusters 2024 client features with standardized numeric variables and one-hot categorical variables. Existing bank `segment` and identifiers are excluded. Three behavioral clusters are fit for clients with history; 17 cold-start clients receive `segment_id=3`.
2. `src/effects.py` estimates monthly response by category and segment-category:

   `delta[u,c,t] = alpha[c,t] + beta[s,c] * rate_pct[u,c,t] * s0[u,c] + error`

   `alpha[c,t]` is a separate category-month intercept. Segment estimates shrink toward the category estimate with `w=n_offers/(n_offers+100)`. Reliability is `low` below 30 informative offers, `medium` from 30, `high` from 100. Informative offers require `s0 > 0`.
3. The three-month expected uplift per ruble of monthly baseline is `3 * beta * rate_pct`. Nominal budget cost per ruble is `3 * rate_pct/100`, matching the official validator. Expected profit subtracts cashback on baseline and incremental spend.
4. `src/optimize_offers.py` greedily selects positive-profit medium/high-reliability options by profit per nominal budget ruble. It enforces allowed rates/categories, at most three categories per segment, one rate per selected category, and the official aggregate budget. No offer is the zero-profit baseline.

## Current run

- Four labels total: three behavioral clusters plus cold-start.
- Silhouette on clients with history: about 0.061; interpret clusters cautiously.
- Holdout: fit January-June 2025, compare July-September against same-category-month controls. Predicted uplift 4.55M RUB, observed uplift 7.28M RUB, category-month correlation 0.536. Calibration is weak; travel category is a major source of the gap.
- Initial greedy portfolio: 3 segment offers, nominal cost 20,299 RUB of 383,128 RUB allowed, estimated profit 2,379 RUB. No-offer baseline is zero estimated spend and zero estimated profit. Treat this comparison as provisional because holdout calibration is weak.

## Reproduce

Run from the repository root with Python 3.12:

```bash
uv run --project ml_model python ml_model/src/segment.py
uv run --project ml_model python ml_model/src/effects.py
uv run --project ml_model python ml_model/src/evaluate_effects.py
uv run --project ml_model python ml_model/src/optimize_offers.py
```

The generated mapping, effects, holdout summary and selected segment offers are saved under `ml_model/` and can be committed. Raw inputs remain under `data/processed/` in Git LFS.

ROC AUC is not a metric for clustering or causal cashback uplift. It applies only to a separate binary outcome model such as purchase/no purchase and does not establish campaign profitability.
