
from datetime import datetime

from pydantic import BaseModel, Field


class TrafficPredictionRequest(BaseModel):

    junction: int = Field(
        ...,
        ge=1,
        description="Supported traffic junction ID"
    )

    target_datetime: datetime = Field(
        ...,
        description="Date and time for traffic prediction"
    )


class TrafficPredictionResponse(BaseModel):

    junction: int

    predicted_vehicles: float

    rolling_mean: float

    traffic_level: str

    traffic_recommendation: str

    message: str
