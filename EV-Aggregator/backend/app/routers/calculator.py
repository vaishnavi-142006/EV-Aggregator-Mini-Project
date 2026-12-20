from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.booking import CalculatorEstimateRequest, CalculatorEstimateResponse
from app.schemas.common import ApiResponse
from app.services.calculator_service import estimate_with_comparisons

router = APIRouter(prefix="/calculator", tags=["Cost & Time Calculator"])


@router.post("/estimate", response_model=ApiResponse[CalculatorEstimateResponse])
def calculate_estimate(payload: CalculatorEstimateRequest, db: Session = Depends(get_db)):
    return ApiResponse(data=estimate_with_comparisons(db, payload))
