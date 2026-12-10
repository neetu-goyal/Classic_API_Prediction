from pydantic import BaseModel, Field


class TrafficPredictionRequest(BaseModel):

    Junction: int = Field(..., ge=1)
    Hour: int = Field(..., ge=0, le=23)
    Day: int = Field(..., ge=1, le=31)
    Month: int = Field(..., ge=1, le=12)
    DayOfWeek: int = Field(..., ge=0, le=6)
    IsWeekend: int = Field(..., ge=0, le=1)
    Rolling_Mean_3: float = Field(..., ge=0)


class TrafficPredictionResponse(BaseModel):

    junction: int
    predicted_vehicles: float
    message: str