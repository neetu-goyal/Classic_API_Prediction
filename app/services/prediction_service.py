
import joblib
import pandas as pd

from pathlib import Path


# --------------------------------------------------
# PATH CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = BASE_DIR / "models" / "traffic_prediction_model.pkl"
DATA_PATH = BASE_DIR / "data" / "traffic_cleaned.csv"


# --------------------------------------------------
# LOAD MODEL
# --------------------------------------------------

if not MODEL_PATH.exists():
    raise FileNotFoundError(
        f"Trained model not found: {MODEL_PATH}"
    )

if not DATA_PATH.exists():
    raise FileNotFoundError(
        f"Traffic dataset not found: {DATA_PATH}"
    )

model_bundle = joblib.load(MODEL_PATH)

model = model_bundle["model"]
feature_columns = model_bundle["features"]


# Expected model features
EXPECTED_FEATURES = [
    "Junction",
    "Hour",
    "Day",
    "Month",
    "DayOfWeek",
    "IsWeekend",
    "Rolling_Mean_3"
]

if list(feature_columns) != EXPECTED_FEATURES:
    raise ValueError(
        "Model feature columns do not match expected features."
    )


# --------------------------------------------------
# LOAD HISTORICAL DATA
# --------------------------------------------------

df = pd.read_csv(DATA_PATH)

required_columns = ["Junction", "DateTime", "Vehicles"]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing dataset columns: {missing_columns}"
    )

df["DateTime"] = pd.to_datetime(
    df["DateTime"],
    errors="coerce"
)

df = df.dropna(
    subset=["Junction", "DateTime", "Vehicles"]
)

df = df.sort_values(
    ["Junction", "DateTime"]
).reset_index(drop=True)


# --------------------------------------------------
# ROLLING MEAN CALCULATION
# --------------------------------------------------

def get_rolling_mean(junction, target_datetime):

    history = df[
        (df["Junction"] == junction) &
        (df["DateTime"] < target_datetime)
    ]

    last_three = history["Vehicles"].tail(3)

    if len(last_three) < 3:
        raise ValueError(
            f"Not enough historical observations for Junction {junction}."
        )

    return float(last_three.mean())


# --------------------------------------------------
# TRAFFIC PREDICTION
# --------------------------------------------------
# --------------------------------------------------
# TRAFFIC STATUS CLASSIFICATION
# --------------------------------------------------

def classify_traffic(predicted_vehicles):

    vehicles = max(0, float(predicted_vehicles))

    if vehicles <= 15:
        level = "Low"
        recommendation = "Traffic is relatively light."

    elif vehicles <= 27:
        level = "Moderate"
        recommendation = "Monitor traffic conditions."

    else:
        level = "High"
        recommendation = (
            "Increased traffic is predicted. "
            "Monitor this junction."
        )

    return {
        "traffic_level": level,
        "traffic_recommendation": recommendation
    }


def predict_traffic(junction, target_datetime):

    if junction < 1:
        raise ValueError(
            "Junction must be greater than or equal to 1."
        )

    target_datetime = pd.to_datetime(
        target_datetime,
        errors="raise"
    )

    if pd.isna(target_datetime):
        raise ValueError("Invalid target date and time.")

    rolling_mean = get_rolling_mean(
        junction,
        target_datetime
    )

    weekday = target_datetime.weekday()

    input_data = {
        "Junction": junction,
        "Hour": target_datetime.hour,
        "Day": target_datetime.day,
        "Month": target_datetime.month,
        "DayOfWeek": weekday,
        "IsWeekend": int(weekday >= 5),
        "Rolling_Mean_3": rolling_mean
    }

    input_df = pd.DataFrame(
        [input_data],
        columns=feature_columns
    )

    prediction = model.predict(input_df)

    predicted_vehicles = round(
        float(prediction[0]), 2
    )

    traffic_status = classify_traffic(
        predicted_vehicles
    )

    return {
        "junction": junction,
        "predicted_vehicles": predicted_vehicles,
        "rolling_mean": round(rolling_mean, 2),
        "traffic_level": traffic_status["traffic_level"],
        "traffic_recommendation": traffic_status[
            "traffic_recommendation"
        ],
        "data_type": "Historical-data-based estimate",
        "last_training_data": "2017-06-30"
    }

    

# --------------------------------------------------
# TEST
# --------------------------------------------------

if __name__ == "__main__":

    result = predict_traffic(
        junction=1,
        target_datetime="2017-07-01 00:00:00"
    )

    print("\nTraffic Prediction Result:")
    print(result)
