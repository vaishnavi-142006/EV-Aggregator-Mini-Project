"""CLI script to train and persist the Random Forest EV demand prediction model."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ml.demand_model import train_and_persist_demand_model


if __name__ == "__main__":
    bundle = train_and_persist_demand_model(db=None)
    print("Trained demand model:", bundle["version"])
    print("Synthetic dataset:", bundle["is_synthetic"])
    print("Metrics:", bundle["metrics"])
