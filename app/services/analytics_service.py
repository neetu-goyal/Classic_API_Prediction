
import pandas as pd
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Dataset path
DATA_PATH = BASE_DIR / "data" / "raw" / "train.csv"


def load_traffic_data():
    """Load historical traffic dataset."""
    df = pd.read_csv(DATA_PATH)

    df["DateTime"] = pd.to_datetime(df["DateTime"])

    return df


def get_dataset_overview():
    """Return overall dataset information."""
    df = load_traffic_data()

    return {
        "total_records": int(len(df)),
        "total_junctions": int(df["Junction"].nunique()),
        "total_vehicles": int(df["Vehicles"].sum()),
        "average_vehicles": round(float(df["Vehicles"].mean()), 2),
        "maximum_vehicles": int(df["Vehicles"].max()),
        "minimum_vehicles": int(df["Vehicles"].min())
    }


def get_junction_analytics():
    """Calculate traffic statistics for each junction."""
    df = load_traffic_data()

    result = (
        df.groupby("Junction")["Vehicles"]
        .agg(["sum", "mean", "max"])
        .reset_index()
    )

    return result.round(2).to_dict(orient="records")


def get_hourly_analytics():
    """Calculate average traffic for each hour."""
    df = load_traffic_data()

    df["Hour"] = df["DateTime"].dt.hour

    result = (
        df.groupby("Hour")["Vehicles"]
        .mean()
        .reset_index()
    )

    result["Vehicles"] = result["Vehicles"].round(2)

    return result.to_dict(orient="records")

