from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

KARNATAKA_CITIES = ["Davanagere", "Bengaluru", "Mysuru", "Hubballi", "Shivamogga"]


def generate_synthetic_demand_dataset(days: int = 45, seed: int = 42) -> pd.DataFrame:
    """
    Generate a clearly labelled synthetic hourly EV charging demand dataset
    for academic demonstration when historical database records are sparse.
    """
    rng = np.random.default_rng(seed)
    from app.services.timing import IST

    start = datetime.now(IST).replace(minute=0, second=0, microsecond=0) - timedelta(days=days)
    rows = []

    city_base = {
        "Bengaluru": 3.4,
        "Mysuru": 1.8,
        "Hubballi": 1.6,
        "Davanagere": 1.5,
        "Shivamogga": 1.3,
    }

    for hour_idx in range(days * 24):
        ts = start + timedelta(hours=hour_idx)
        hour = ts.hour
        dow = ts.weekday()
        month = ts.month
        is_weekend = 1 if dow >= 5 else 0

        # Realistic bimodal EV charging curve: morning commute (8-11) & evening peak (17-22)
        morning_wave = 1.6 * np.exp(-((hour - 9.5) ** 2) / 4.5)
        evening_wave = 2.4 * np.exp(-((hour - 19.5) ** 2) / 6.0)
        midday_solar_wave = 0.9 * np.exp(-((hour - 14.0) ** 2) / 5.0)
        time_profile = 0.35 + morning_wave + evening_wave + midday_solar_wave

        for city in KARNATAKA_CITIES:
            for charger_type in ["AC", "DC"]:
                price = float(
                    rng.uniform(11.0, 15.5) if charger_type == "AC" else rng.uniform(16.0, 22.0)
                )
                base = city_base[city] * (1.25 if charger_type == "DC" else 0.95)
                weekend_mult = 1.15 if is_weekend else 1.0
                price_elasticity = max(0.65, 1.25 - (price - 12.0) * 0.03)
                expected = max(0.1, base * time_profile * weekend_mult * price_elasticity)
                sessions = float(max(0, round(expected + rng.normal(0, 0.35), 2)))
                avg_duration = float(round(75 if charger_type == "AC" else 38, 1))
                energy_kwh = float(round(sessions * (14.5 if charger_type == "AC" else 24.0), 2))

                rows.append(
                    {
                        "timestamp": ts,
                        "city": city,
                        "charger_type": charger_type,
                        "hour": hour,
                        "day_of_week": dow,
                        "month": month,
                        "is_weekend": is_weekend,
                        "price_per_kwh": round(price, 2),
                        "avg_duration_min": avg_duration,
                        "energy_kwh": energy_kwh,
                        "sessions_demand": sessions,
                    }
                )

    df = pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)
    return df
