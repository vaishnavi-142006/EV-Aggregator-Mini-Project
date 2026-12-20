import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import StringIO

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_host
from app.database.connection import get_db
from app.models.booking import ChargingSession
from app.models.finance import HostEarning
from app.models.host import Host
from app.models.station import ChargingStation
from app.schemas.common import ApiResponse
from app.schemas.payment import (
    EarningsTimeseriesPoint,
    HostEarningsSummaryResponse,
    StationRevenueItem,
)
from app.utils.pdf_generator import generate_host_earnings_pdf

router = APIRouter(prefix="/earnings", tags=["Host Earnings & Analytics"])


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def build_host_earnings_summary(
    db: Session,
    host: Host,
    period: str = "monthly",
    preloaded_stations: list[ChargingStation] | None = None,
) -> HostEarningsSummaryResponse:
    now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=today_start.weekday())
    month_start = today_start.replace(day=1)
    year_start = month_start.replace(month=1)

    entries = (
        db.query(HostEarning)
        .filter(HostEarning.host_id == host.id, HostEarning.is_reversed.is_(False))
        .order_by(HostEarning.earned_at.desc())
        .all()
    )
    stations = (
        preloaded_stations
        if preloaded_stations is not None
        else db.query(ChargingStation)
        .filter(ChargingStation.host_id == host.id, ChargingStation.is_deleted.is_(False))
        .all()
    )
    station_map = {s.id: s for s in stations}

    today_sum = Decimal("0.00")
    week_sum = Decimal("0.00")
    month_sum = Decimal("0.00")
    year_sum = Decimal("0.00")
    gross_sum = Decimal("0.00")
    elec_sum = Decimal("0.00")
    comm_sum = Decimal("0.00")
    net_sum = Decimal("0.00")
    energy_sum = Decimal("0.000")

    by_station = defaultdict(
        lambda: {"gross": Decimal("0"), "net": Decimal("0"), "energy": Decimal("0"), "count": 0}
    )
    by_bucket = defaultdict(lambda: {"gross": 0.0, "net": 0.0, "energy": 0.0})

    for e in entries:
        ts = _ensure_utc(e.earned_at).astimezone(now.tzinfo)
        gross_sum += e.gross_revenue_inr
        elec_sum += e.electricity_expense_inr
        comm_sum += e.platform_commission_inr
        net_sum += e.net_profit_inr
        energy_sum += e.energy_supplied_kwh

        if ts >= today_start:
            today_sum += e.net_profit_inr
        if ts >= week_start:
            week_sum += e.net_profit_inr
        if ts >= month_start:
            month_sum += e.net_profit_inr
        if ts >= year_start:
            year_sum += e.net_profit_inr

        by_station[e.station_id]["gross"] += e.gross_revenue_inr
        by_station[e.station_id]["net"] += e.net_profit_inr
        by_station[e.station_id]["energy"] += e.energy_supplied_kwh
        by_station[e.station_id]["count"] += 1

        if period == "daily":
            bucket = ts.strftime("%Y-%m-%d")
        elif period == "weekly":
            bucket = f"{ts.isocalendar().year}-W{ts.isocalendar().week:02d}"
        elif period == "yearly":
            bucket = ts.strftime("%Y")
        else:
            bucket = ts.strftime("%Y-%m")

        by_bucket[bucket]["gross"] += float(e.gross_revenue_inr)
        by_bucket[bucket]["net"] += float(e.net_profit_inr)
        by_bucket[bucket]["energy"] += float(e.energy_supplied_kwh)

    station_items = []
    total_util_pct = Decimal("0.00")
    for s in stations:
        agg = by_station[s.id]
        # Utilization approximation: total billed hours in last 30 days / (30 * 16 operating hours)
        sess_hours = Decimal("0")
        if s.power_rating_kw > 0:
            sess_hours = agg["energy"] / s.power_rating_kw
        util = min(
            Decimal("100.00"), ((sess_hours / Decimal("480")) * Decimal("100")).quantize(Decimal("0.01"))
        )
        total_util_pct += util
        station_items.append(
            StationRevenueItem(
                station_id=s.id,
                station_name=s.name,
                city=s.city,
                gross_revenue_inr=agg["gross"],
                net_profit_inr=agg["net"],
                energy_kwh=agg["energy"],
                sessions_count=agg["count"],
                utilization_pct=util,
            )
        )

    avg_util = (
        (total_util_pct / Decimal(len(stations))).quantize(Decimal("0.01"))
        if stations
        else Decimal("0.00")
    )
    timeseries = [
        EarningsTimeseriesPoint(
            label=k,
            gross_revenue_inr=round(v["gross"], 2),
            net_profit_inr=round(v["net"], 2),
            energy_kwh=round(v["energy"], 2),
        )
        for k, v in sorted(by_bucket.items())
    ]

    recent = [
        {
            "id": e.id,
            "station_id": e.station_id,
            "station_name": station_map[e.station_id].name
            if e.station_id in station_map
            else f"Station #{e.station_id}",
            "gross_revenue_inr": float(e.gross_revenue_inr),
            "electricity_expense_inr": float(e.electricity_expense_inr),
            "platform_commission_inr": float(e.platform_commission_inr),
            "net_profit_inr": float(e.net_profit_inr),
            "energy_supplied_kwh": float(e.energy_supplied_kwh),
            "earned_at": e.earned_at.isoformat(),
        }
        for e in entries[:30]
    ]

    return HostEarningsSummaryResponse(
        today_earnings_inr=today_sum,
        weekly_earnings_inr=week_sum,
        monthly_earnings_inr=month_sum,
        yearly_earnings_inr=year_sum,
        lifetime_earnings_inr=net_sum,
        gross_revenue_inr=gross_sum,
        electricity_expense_inr=elec_sum,
        platform_commission_inr=comm_sum,
        net_profit_inr=net_sum,
        total_energy_kwh=energy_sum,
        charger_utilization_pct=avg_util,
        station_breakdown=station_items,
        timeseries=timeseries,
        recent_entries=recent,
    )


@router.get("/summary", response_model=ApiResponse[HostEarningsSummaryResponse])
def get_earnings_summary(
    period: str = Query(default="monthly", pattern="^(daily|weekly|monthly|yearly)$"),
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    return ApiResponse(data=build_host_earnings_summary(db, host, period))


@router.get("/export/csv")
def export_earnings_csv(
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    summary = build_host_earnings_summary(db, host, "monthly")
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Date",
            "Station",
            "Energy (kWh)",
            "Gross (INR)",
            "Electricity Expense (INR)",
            "Commission (INR)",
            "Net Profit (INR)",
        ]
    )
    for row in summary.recent_entries:
        writer.writerow(
            [
                row["earned_at"],
                row["station_name"],
                row["energy_supplied_kwh"],
                row["gross_revenue_inr"],
                row["electricity_expense_inr"],
                row["platform_commission_inr"],
                row["net_profit_inr"],
            ]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="ev_aggregator_host_earnings.csv"'},
    )


@router.get("/export/pdf")
def export_earnings_pdf(
    host: Host = Depends(get_current_host),
    db: Session = Depends(get_db),
):
    summary = build_host_earnings_summary(db, host, "monthly")
    pdf_bytes = generate_host_earnings_pdf(
        host.business_name or f"Host #{host.id}",
        summary.model_dump(mode="json"),
        summary.recent_entries,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="ev_aggregator_host_earnings.pdf"'},
    )
