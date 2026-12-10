import joblib
import pandas as pd
from pathlib import Path

# Project root directory
BASE_DIR = Path(__file__).resolve().parents[2]

# Load trained model
MODEL_PATH = BASE_DIR / "models" / "traffic_prediction_model.pkl"

model_bundle = joblib.load(MODEL_PATH)

model = model_bundle["model"]
feature_columns = model_bundle["features"]


def predict_traffic(input_data):

    input_df = pd.DataFrame(
        [input_data],
        columns=feature_columns
    )

    prediction = model.predict(input_df)

    return round(float(prediction[0]), 2)


if __name__ == "__main__":

    sample_data = {
        "Junction": 1,
        "Hour": 10,
        "Day": 1,
        "Month": 3,
        "DayOfWeek": 2,
        "IsWeekend": 0,
        "Rolling_Mean_3": 51.0
    }

    result = predict_traffic(sample_data)

    print("Predicted Traffic:", result)