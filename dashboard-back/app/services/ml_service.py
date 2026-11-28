from collections.abc import Sequence
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ml_model.backend_api.methods import (
    get_categories,
    get_chart_data,
    get_effects,
    get_overview_metrics,
    get_recommendations,
    get_segments,
    get_users,
    predict_cashback,
)


def categories() -> list[dict]:
    return get_categories()


def overview_metrics() -> dict:
    return get_overview_metrics()


def segments() -> list[dict]:
    return get_segments()


def recommendations() -> list[dict]:
    return get_recommendations()


def effects(segment_id: int | None, category_id: int | None, rate_pct: int | None) -> list[dict]:
    return get_effects(segment_id=segment_id, category_id=category_id, rate_pct=rate_pct)


def chart(chart_id: str) -> dict:
    return get_chart_data(chart_id)


def clients(
    category_ids: Sequence[int] | None,
    period: tuple[str, str] | None,
    limit: int,
    offset: int,
) -> dict:
    return get_users(category_ids=category_ids, period=period, limit=limit, offset=offset)


def cashback_prediction(category_id: int, rate_pct: int) -> dict:
    return predict_cashback(category_id=category_id, rate_pct=rate_pct)
