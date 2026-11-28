from pydantic import BaseModel, Field


class CashbackPredictionRequest(BaseModel):
    category_id: int = Field(gt=0)
    rate_pct: int = Field(gt=0)
