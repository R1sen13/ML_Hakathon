from fastapi import APIRouter, HTTPException, Query

from app.schemas.dashboard import CashbackPredictionRequest
from app.services import ml_service

router = APIRouter(prefix="/api")


@router.get("/metrics/overview")
def overview_metrics() -> dict:
    try:
        return ml_service.overview_metrics()
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail="Исходные ML-данные не найдены") from error


@router.get("/categories")
def list_categories() -> dict:
    try:
        return {"items": ml_service.categories()}
    except FileNotFoundError as error:
        raise HTTPException(503, "Подготовленные ML-данные не найдены") from error


@router.get("/segments")
def list_segments() -> dict:
    try:
        return {"items": ml_service.segments()}
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail="Артефакты сегментации не найдены") from error


@router.get("/recommendations")
def list_recommendations() -> dict:
    try:
        return {"items": ml_service.recommendations()}
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail="Артефакты рекомендаций не найдены") from error


@router.get("/effects")
def list_effects(
    segment_id: int | None = None,
    category_id: int | None = None,
    rate_pct: int | None = None,
) -> dict:
    try:
        return {"items": ml_service.effects(segment_id, category_id, rate_pct)}
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail="Артефакты эффектов не найдены") from error


@router.get("/charts/{chart_id}")
def get_chart(chart_id: str) -> dict:
    try:
        return ml_service.chart(chart_id)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(503, "Подготовленные ML-данные не найдены") from error


@router.get("/clients")
def list_clients(
    category_ids: list[int] | None = Query(default=None),
    start: str | None = None,
    end: str | None = None,
    limit: int = Query(default=50, ge=0, le=1000),
    offset: int = Query(default=0, ge=0),
):
    if (start is None) != (end is None):
        raise HTTPException(400, "start и end должны передаваться вместе")
    period = (start, end) if start is not None and end is not None else None
    try:
        return ml_service.clients(category_ids, period, limit, offset)
    except (ValueError, LookupError) as error:
        raise HTTPException(400, str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(503, "Подготовленные ML-данные не найдены") from error


@router.post("/predictions/cashback")
def get_cashback_prediction(payload: CashbackPredictionRequest) -> dict:
    try:
        return ml_service.cashback_prediction(payload.category_id, payload.rate_pct)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(503, "Подготовленные ML-данные не найдены") from error
