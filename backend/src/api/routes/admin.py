"""Admin routes — Prompt management and model status.

GET  /api/admin/prompts           — List all prompt versions
POST /api/admin/prompts           — Create new prompt version
PUT  /api/admin/prompts/:id/activate — Activate a prompt version
PUT  /api/admin/prompts/:id/weight   — Set A/B test weight
GET  /api/admin/models/status     — Get all model health info
"""

from fastapi import APIRouter, Depends

from src.api.dependencies import verify_api_key
from src.core.schemas import (
    ModelStatusResponse,
    PromptCreateRequest,
    PromptListResponse,
    PromptResponse,
    PromptWeightRequest,
)
from src.services.admin_service import AdminService

router = APIRouter()
_service = AdminService()


# ============================================================
# PROMPTS
# ============================================================


@router.get("/prompts", response_model=PromptListResponse)
async def list_prompts(
    api_key: str = Depends(verify_api_key),
):
    """List all prompt versions."""
    return await _service.list_prompts()


@router.post("/prompts", response_model=PromptResponse, status_code=201)
async def create_prompt(
    request: PromptCreateRequest,
    api_key: str = Depends(verify_api_key),
):
    """Create a new prompt version. Auto-increments version number."""
    return await _service.create_prompt(request)


@router.put("/prompts/{prompt_id}/activate", response_model=PromptResponse)
async def activate_prompt(
    prompt_id: str,
    api_key: str = Depends(verify_api_key),
):
    """Activate a prompt version. Deactivates other versions with same name."""
    return await _service.activate_prompt(prompt_id)


@router.put("/prompts/{prompt_id}/weight", response_model=PromptResponse)
async def update_prompt_weight(
    prompt_id: str,
    request: PromptWeightRequest,
    api_key: str = Depends(verify_api_key),
):
    """Update A/B test traffic weight for a prompt."""
    return await _service.update_prompt_weight(prompt_id, request.weight)


# ============================================================
# MODELS
# ============================================================


@router.get("/models/status", response_model=ModelStatusResponse)
async def get_model_status(
    api_key: str = Depends(verify_api_key),
):
    """Get health and routing info for all configured LLM models."""
    return await _service.get_model_status()
