
from fastapi import FastAPI

from app.routers import prediction, analytics

app = FastAPI(
    title="Traffic Prediction API",
    description="Machine Learning Based Traffic Prediction System",
    version="1.0.0"
)

# Prediction API
app.include_router(prediction.router)

# Analytics API
app.include_router(analytics.router)


@app.get("/")
def home():
    return {
        "message": "Traffic Prediction API is running successfully"
    }
