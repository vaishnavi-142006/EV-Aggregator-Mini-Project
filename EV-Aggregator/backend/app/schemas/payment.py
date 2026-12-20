from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class PaymentCreateRequest(BaseModel):
    booking_id: int
    payment_method: str = Field(pattern="^(upi|debit_card|credit_card|net_banking|wallet|razorpay_test)$")
    idempotency_key: Optional[str] = Field(default=None, max_length=64)
    simulate_failure: bool = False


class RazorpayVerifyRequest(BaseModel):
    payment_id: int
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentResponse(BaseModel):
    id: int
    transaction_id: str
    invoice_number: str
    booking_id: int
    booking_reference: str
    session_id: Optional[int]
    user_id: int
    host_id: int
    station_name: str
    station_city: str
    customer_name: str
    payment_method: str
    gateway_mode: str
    checkout_key: Optional[str] = None
    gateway_order_id: Optional[str]
    energy_kwh: Decimal
    rate_per_kwh: Decimal
    gross_amount_inr: Decimal
    platform_commission_inr: Decimal
    host_net_amount_inr: Decimal
    currency: str
    status: str
    failure_reason: Optional[str]
    paid_at: Optional[datetime]
    created_at: datetime


class StationRevenueItem(BaseModel):
    station_id: int
    station_name: str
    city: str
    gross_revenue_inr: Decimal
    net_profit_inr: Decimal
    energy_kwh: Decimal
    sessions_count: int
    utilization_pct: Decimal


class EarningsTimeseriesPoint(BaseModel):
    label: str
    gross_revenue_inr: float
    net_profit_inr: float
    energy_kwh: float


class HostEarningsSummaryResponse(BaseModel):
    today_earnings_inr: Decimal
    weekly_earnings_inr: Decimal
    monthly_earnings_inr: Decimal
    yearly_earnings_inr: Decimal
    lifetime_earnings_inr: Decimal
    gross_revenue_inr: Decimal
    electricity_expense_inr: Decimal
    platform_commission_inr: Decimal
    net_profit_inr: Decimal
    total_energy_kwh: Decimal
    charger_utilization_pct: Decimal
    station_breakdown: List[StationRevenueItem] = []
    timeseries: List[EarningsTimeseriesPoint] = []
    recent_entries: List[dict] = []
