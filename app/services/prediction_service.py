
import joblib
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = BASE_DIR / "models" / "traffic_prediction_model.pkl"
DATA_PATH = BASE_DIR / "data" / "traffic_cleaned.csv"

# Load trained model
model_bundle = joblib.load(MODEL_PATH)

model = model_bundle["model"]
feature_columns = model_bundle["features"]


def get_rolling_mean(junction, target_datetime):

    df = pd.read_csv(DATA_PATH)

    df["DateTime"] = pd.to_datetime(df["DateTime"])

    df = df.sort_values(["Junction", "DateTime"])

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


def predict_traffic(junction, target_datetime):

    target_datetime = pd.to_datetime(target_datetime)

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

    return {
        "junction": junction,
        "predicted_vehicles": round(float(prediction[0]), 2),
        "rolling_mean": round(rolling_mean, 2),
        "data_type": "Historical-data-based estimate",
        "last_training_data": "2017-06-30"
    }


if __name__ == "__main__":

    result = predict_traffic(
        junction=1,
        target_datetime="2017-07-01 00:00:00"
    )

    print(result)
