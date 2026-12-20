from datetime import datetime, timezone, timedelta
from app.services.timing import IST
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.ml.synthetic_data import KARNATAKA_CITIES, generate_synthetic_demand_dataset
from app.models.booking import Booking
from app.models.station import ChargingStation

try:
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.metrics import mean_absolute_error, root_mean_squared_error

    SKLEARN_AVAILABLE = True
except Exception:
    SKLEARN_AVAILABLE = False


class NumpyRegressionTree:
    """Pure-NumPy CART regression tree fallback when sklearn binaries are blocked by OS policy."""

    def __init__(self, max_depth: int = 8, min_samples_leaf: int = 3) -> None:
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.tree: Any = None

    def _fit_node(self, X: np.ndarray, y: np.ndarray, depth: int) -> Any:
        if depth >= self.max_depth or len(y) <= self.min_samples_leaf * 2 or np.std(y) < 1e-6:
            return float(np.mean(y))
        best_feat, best_thresh, best_mse = -1, 0.0, float("inf")
        n_samples, n_features = X.shape
        feat_indices = np.random.choice(n_features, size=max(1, n_features // 2), replace=False)
        for f in feat_indices:
            vals = np.unique(X[:, f])
            if len(vals) <= 1:
                continue
            thresholds = np.quantile(vals, np.linspace(0.15, 0.85, min(8, len(vals))))
            for t in thresholds:
                left = y[X[:, f] <= t]
                right = y[X[:, f] > t]
                if len(left) < self.min_samples_leaf or len(right) < self.min_samples_leaf:
                    continue
                mse = (len(left) * np.var(left) + len(right) * np.var(right)) / n_samples
                if mse < best_mse:
                    best_feat, best_thresh, best_mse = int(f), float(t), float(mse)
        if best_feat == -1:
            return float(np.mean(y))
        mask = X[:, best_feat] <= best_thresh
        return (
            best_feat,
            best_thresh,
            self._fit_node(X[mask], y[mask], depth + 1),
            self._fit_node(X[~mask], y[~mask], depth + 1),
        )

    def fit(self, X: np.ndarray, y: np.ndarray) -> None:
        self.tree = self._fit_node(X, y, 0)

    def _pred_row(self, row: np.ndarray, node: Any) -> float:
        if not isinstance(node, tuple):
            return float(node)
        f, t, left, right = node
        return self._pred_row(row, left if row[f] <= t else right)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.array([self._pred_row(row, self.tree) for row in X], dtype=float)


class NumpyRandomForestRegressor:
    """Pure-NumPy Bagged Random Forest fallback mirroring RandomForestRegressor API."""

    def __init__(
        self,
        n_estimators: int = 30,
        max_depth: int = 8,
        min_samples_leaf: int = 3,
        random_state: int = 42,
    ) -> None:
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.random_state = random_state
        self.trees: List[NumpyRegressionTree] = []

    def fit(self, X: pd.DataFrame, y: pd.Series) -> None:
        np.random.seed(self.random_state)
        X_arr = np.asarray(X, dtype=float)
        y_arr = np.asarray(y, dtype=float)
        n = len(X_arr)
        self.trees = []
        for _ in range(self.n_estimators):
            idx = np.random.choice(n, size=n, replace=True)
            t = NumpyRegressionTree(max_depth=self.max_depth, min_samples_leaf=self.min_samples_leaf)
            t.fit(X_arr[idx], y_arr[idx])
            self.trees.append(t)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_arr = np.asarray(X, dtype=float)
        all_preds = np.array([t.predict(X_arr) for t in self.trees])
        return np.mean(all_preds, axis=0)


def _mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    if SKLEARN_AVAILABLE:
        return float(mean_absolute_error(y_true, y_pred))
    return float(np.mean(np.abs(np.asarray(y_true) - np.asarray(y_pred))))


def _rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    if SKLEARN_AVAILABLE:
        return float(root_mean_squared_error(y_true, y_pred))
    return float(np.sqrt(np.mean((np.asarray(y_true) - np.asarray(y_pred)) ** 2)))


CITY_MAP = {c: idx for idx, c in enumerate(KARNATAKA_CITIES)}
CHARGER_TYPE_MAP = {"AC": 0, "DC": 1}

FEATURE_COLS = [
    "hour",
    "day_of_week",
    "month",
    "is_weekend",
    "price_per_kwh",
    "city_code",
    "charger_type_code",
]


def _artifact_path() -> Path:
    d = Path(settings.ML_ARTIFACTS_DIR)
    d.mkdir(parents=True, exist_ok=True)
    return d / "demand_rf_v2.joblib"


def _build_training_dataframe(db: Session | None = None) -> tuple[pd.DataFrame, bool]:
    """Use historical DB bookings if >= 100 rows exist; otherwise use labelled synthetic dataset."""
    if db is not None:
        rows = (
            db.query(Booking, ChargingStation)
            .join(ChargingStation, Booking.station_id == ChargingStation.id)
            .filter(
                Booking.status.in_(["paid", "completed", "refunded"]),
                ChargingStation.is_demo_sample.is_(False),
                Booking.start_time < datetime.now(timezone.utc),
            )
            .order_by(Booking.start_time.asc())
            .all()
        )
        if len(rows) >= 100:
            records = []
            for b, st in rows:
                ts = b.start_time
                ts = (ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)).astimezone(IST)
                records.append(
                    {
                        "timestamp": ts.replace(minute=0, second=0, microsecond=0),
                        "city": st.city,
                        "charger_type": st.current_type,
                        "hour": ts.hour,
                        "day_of_week": ts.weekday(),
                        "month": ts.month,
                        "is_weekend": 1 if ts.weekday() >= 5 else 0,
                        "price_per_kwh": float(b.agreed_price_per_kwh),
                        "avg_duration_min": float(b.duration_minutes),
                        "energy_kwh": float(b.estimated_energy_kwh),
                    }
                )
            raw_df = pd.DataFrame(records)
            agg = (
                raw_df.groupby(
                    ["timestamp", "city", "charger_type", "hour", "day_of_week", "month", "is_weekend"]
                )
                .agg(
                    price_per_kwh=("price_per_kwh", "mean"),
                    avg_duration_min=("avg_duration_min", "mean"),
                    energy_kwh=("energy_kwh", "sum"),
                    sessions_demand=("price_per_kwh", "count"),
                )
                .reset_index()
                .sort_values("timestamp")
            )
            # Include zero-booking hours, without using future targets as features.
            series = []
            for (city, kind), g in agg.groupby(["city", "charger_type"]):
                index = pd.date_range(g.timestamp.min(), g.timestamp.max(), freq="h")
                block = g.set_index("timestamp").reindex(index)
                block["timestamp"] = index
                block["city"] = city
                block["charger_type"] = kind
                block["hour"] = index.hour
                block["month"] = index.month
                block["day_of_week"] = index.weekday
                block["is_weekend"] = (index.weekday >= 5).astype(int)
                block["sessions_demand"] = block.sessions_demand.fillna(0)
                block["price_per_kwh"] = block.price_per_kwh.ffill()
                series.append(block)
            history = pd.concat(series, ignore_index=True).sort_values("timestamp")
            if history.timestamp.nunique() >= 5:
                return history, False

    return generate_synthetic_demand_dataset(days=45), True


def train_and_persist_demand_model(db: Session | None = None) -> Dict[str, Any]:
    df, is_synthetic = _build_training_dataframe(db)
    codes = {**CITY_MAP}
    for c in sorted(df.city.unique()):
        codes.setdefault(c, len(codes))
    df["city_code"] = df["city"].map(codes)
    df["charger_type_code"] = df["charger_type"].map(lambda t: CHARGER_TYPE_MAP.get(t, 0))

    hours = sorted(df.timestamp.unique())
    cutoff = hours[int(len(hours) * 0.8)]
    train_df = df.loc[df.timestamp < cutoff]
    test_df = df.loc[df.timestamp >= cutoff]

    X_train = train_df[FEATURE_COLS]
    y_train = train_df["sessions_demand"]
    X_test = test_df[FEATURE_COLS]
    y_test = test_df["sessions_demand"]

    if SKLEARN_AVAILABLE:
        model = RandomForestRegressor(
            n_estimators=120,
            max_depth=10,
            min_samples_leaf=3,
            random_state=42,
            n_jobs=-1,
        )
        engine_name = "scikit-learn RandomForestRegressor"
    else:
        model = NumpyRandomForestRegressor(n_estimators=30, max_depth=8, min_samples_leaf=3, random_state=42)
        engine_name = "NumPy RandomForestRegressor (AppControl fallback)"

    model.fit(X_train, y_train)
    preds = model.predict(X_test)

    hourly_means = train_df.groupby("hour")["sessions_demand"].mean().to_dict()
    global_mean = float(y_train.mean())
    baseline_preds = np.array([hourly_means.get(int(h), global_mean) for h in X_test["hour"]])

    rf_mae = round(_mae(y_test, preds), 4)
    rf_rmse = round(_rmse(y_test, preds), 4)
    base_mae = round(_mae(y_test, baseline_preds), 4)
    base_rmse = round(_rmse(y_test, baseline_preds), 4)

    version = f"rf-demand-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    bundle = {
        "model": model,
        "engine": engine_name,
        "cities": codes,
        "version": version,
        "is_synthetic": is_synthetic,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "metrics": {
            "model_mae": rf_mae,
            "model_rmse": rf_rmse,
            "baseline_mae": base_mae,
            "baseline_rmse": base_rmse,
            "evaluation_split": "chronological_80_20",
        },
        "hourly_means": hourly_means,
    }
    joblib.dump(bundle, _artifact_path())
    return bundle


def load_or_train_model(db: Session | None = None) -> Dict[str, Any]:
    path = _artifact_path()
    if path.exists():
        try:
            return joblib.load(path)
        except Exception:
            pass
    return train_and_persist_demand_model(db)


def predict_24h_demand(
    db: Session,
    city: str = "Davanagere",
    charger_type: str = "AC",
    price_per_kwh: float = 14.0,
    day_of_week: int | None = None,
) -> Dict[str, Any]:
    bundle = load_or_train_model(db)
    model = bundle["model"]
    now = datetime.now(IST)
    dow = day_of_week if day_of_week is not None else now.weekday()
    is_weekend = 1 if dow >= 5 else 0
    city_code = bundle["cities"].get(city, -1)
    type_code = CHARGER_TYPE_MAP.get(charger_type.upper(), 0)
    kwh_per_session = 14.5 if charger_type.upper() == "AC" else 24.0

    feature_rows = []
    for hour in range(24):
        feature_rows.append(
            {
                "hour": hour,
                "day_of_week": dow,
                "month": now.month,
                "is_weekend": is_weekend,
                "price_per_kwh": price_per_kwh,
                "city_code": city_code,
                "charger_type_code": type_code,
            }
        )

    X_batch = pd.DataFrame(feature_rows)[FEATURE_COLS]
    batch_preds = model.predict(X_batch)

    rows: List[dict] = []
    for hour, raw_pred in enumerate(batch_preds):
        pred_sessions = max(0.0, float(round(raw_pred, 2)))
        util_pct = min(100.0, round((pred_sessions / 5.0) * 100.0, 1))
        est_energy = round(pred_sessions * kwh_per_session, 2)
        rows.append(
            {
                "hour": hour,
                "hour_label": f"{hour:02d}:00",
                "predicted_sessions": pred_sessions,
                "expected_utilization_pct": util_pct,
                "estimated_energy_kwh": est_energy,
                "pricing_opportunity": "Peak Surge (+15-20%)"
                if util_pct >= 65
                else ("Off-Peak Discount (-15%)" if util_pct <= 30 else "Standard Tariff"),
            }
        )

    sorted_by_demand = sorted(rows, key=lambda r: -r["predicted_sessions"])
    peak_hours = [r["hour_label"] for r in sorted_by_demand[:4]]
    low_hours = [r["hour_label"] for r in sorted_by_demand[-4:]]
    recommended_hours = [r["hour_label"] for r in rows if r["expected_utilization_pct"] >= 35]

    return {
        "city": city,
        "charger_type": charger_type.upper(),
        "day_of_week": dow,
        "engine": bundle.get("engine", "RandomForestRegressor"),
        "is_synthetic_dataset": bundle["is_synthetic"],
        "disclaimer": (
            "Synthetic Karnataka example. Retrain after 100 completed non-sample bookings across multiple hours."
            if bundle["is_synthetic"]
            else "Trained on historical platform booking records."
        ),
        "model_version": bundle["version"],
        "evaluation": {
            **bundle["metrics"],
            "train_rows": bundle.get("train_rows"),
            "test_rows": bundle.get("test_rows"),
            "trained_at": bundle.get("trained_at"),
            "data_source": "synthetic" if bundle["is_synthetic"] else "completed_bookings",
        },
        "peak_demand_hours": peak_hours,
        "low_demand_hours": low_hours,
        "recommended_operating_hours": recommended_hours,
        "hourly_forecast": rows,
    }
