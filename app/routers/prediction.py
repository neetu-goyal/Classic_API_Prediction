from fastapi import APIRouter
from app.schemas.traffic_schema import (
    TrafficPredictionRequest,
    TrafficPredictionResponse
)
from app.services.prediction_service import predict_traffic

router = APIRouter(
    prefix="/traffic",
    tags=["Traffic Prediction"]
)


@router.post("/predict", response_model=TrafficPredictionResponse)
def predict(request: TrafficPredictionRequest):

    input_data = request.model_dump()

    prediction = predict_traffic(input_data)

    return TrafficPredictionResponse(
        junction=request.Junction,
        predicted_vehicles=prediction,
        message="Traffic prediction generated successfully"
    )

