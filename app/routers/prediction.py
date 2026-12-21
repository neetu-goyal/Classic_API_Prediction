
from fastapi import APIRouter, HTTPException

from app.schemas.traffic_schema import (
    TrafficPredictionRequest,
    TrafficPredictionResponse
)

from app.services.prediction_service import predict_traffic


router = APIRouter(
    prefix="/traffic",
    tags=["Traffic Prediction"]
)


@router.post(
    "/predict",
    response_model=TrafficPredictionResponse
)
def predict(request: TrafficPredictionRequest):

    try:

        prediction = predict_traffic(
            junction=request.junction,
            target_datetime=request.target_datetime
        )

        return TrafficPredictionResponse(
            junction=prediction["junction"],
            predicted_vehicles=prediction["predicted_vehicles"],
            rolling_mean=prediction["rolling_mean"],
            traffic_level=prediction["traffic_level"],
            traffic_recommendation=prediction[
                "traffic_recommendation"
            ],
            message="Traffic prediction generated successfully"
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception:

        raise HTTPException(
            status_code=500,
            detail="Internal server error while generating traffic prediction."
        )
