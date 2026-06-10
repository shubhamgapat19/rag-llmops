"""Metrics routes — Observability dashboard data.

GET /api/metrics/overview  — Dashboard summary (cost, latency, cache rate)
GET /api/metrics/traces    — Recent request traces
GET /api/metrics/cost      — Daily cost breakdown
"""

from fastapi import APIRouter, Depends, Query

from src.api.dependencies import verify_api_key
from src.core.schemas import MetricsOverview, TraceListResponse
from src.services.admin_service import AdminService

router = APIRouter()
_service = AdminService()


@router.get("/overview", response_model=MetricsOverview)
async def get_metrics_overview(
    days: int = Query(default=7, ge=1, le=90),
    api_key: str = Depends(verify_api_key),
):
    """Get dashboard overview metrics for the specified period."""
    return await _service.get_metrics_overview(days=days)


@router.get("/traces", response_model=TraceListResponse)
async def get_traces(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    model: str | None = Query(default=None),
    cache_hit: bool | None = Query(default=None),
    api_key: str = Depends(verify_api_key),
):
    """Get recent request traces with optional filters."""
    return await _service.get_traces(
        page=page,
        limit=limit,
        model=model,
        cache_hit=cache_hit,
    )


@router.get("/cost")
async def get_cost_breakdown(
    days: int = Query(default=7, ge=1, le=90),
    api_key: str = Depends(verify_api_key),
):
    """Get daily cost breakdown per model."""
    return await _service.get_cost_breakdown(days=days)
