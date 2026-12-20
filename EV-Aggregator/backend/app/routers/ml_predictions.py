from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.database.connection import get_db
from app.ml.demand_model import predict_24h_demand, train_and_persist_demand_model
from app.models.auth import User
from app.schemas.common import ApiResponse

router = APIRouter(prefix="/ml", tags=["Machine Learning Demand Prediction"])


@router.get("/demand-forecast", response_model=ApiResponse[dict])
def get_demand_forecast(
    city: str = Query(default="Davanagere"),
    charger_type: str = Query(default="AC", pattern="^(AC|DC)$"),
    price_per_kwh: float = Query(default=14.0, gt=1, le=200),
    day_of_week: Optional[int] = Query(default=None, ge=0, le=6),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return ApiResponse(
        data=predict_24h_demand(
            db=db,
            city=city,
            charger_type=charger_type,
            price_per_kwh=price_per_kwh,
            day_of_week=day_of_week,
        )
    )


@router.post("/retrain", response_model=ApiResponse[dict])
def retrain_model(
    current_user: User = Depends(require_roles("admin", "charging_host")),
    db: Session = Depends(get_db),
):
    bundle = train_and_persist_demand_model(db)
    return ApiResponse(
        message="Demand prediction model retrained",
        data={
            "version": bundle["version"],
            "is_synthetic": bundle["is_synthetic"],
            "train_rows": bundle["train_rows"],
            "test_rows": bundle["test_rows"],
            "metrics": bundle["metrics"],
        },
    )
