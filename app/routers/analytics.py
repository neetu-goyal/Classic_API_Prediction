
from fastapi import APIRouter

from app.services.analytics_service import (
    get_dataset_overview,
    get_junction_analytics,
    get_hourly_analytics
)

router = APIRouter(
    prefix="/analytics",
    tags=["Traffic Analytics"]
)


@router.get("/overview")
def dataset_overview():
    return get_dataset_overview()


@router.get("/junctions")
def junction_analytics():
    return get_junction_analytics()


@router.get("/hourly")
def hourly_analytics():
    return get_hourly_analytics()
