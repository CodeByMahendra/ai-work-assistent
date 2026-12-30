from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.cost_tracker import get_cost_tracker
from app.core.token_tracker import get_token_tracker

router = APIRouter(tags=["Observability"])


@router.get(
    "/usage",
    summary="Token usage, estimated cost, and model allowlist summary",
    description=(
        "Reports in-memory token usage since server startup (distinguishing actual provider-reported "
        "tokens from local estimates), configured pricing models, and allowed Gemini models."
    ),
)
def get_usage_summary(settings: Settings = Depends(get_settings)) -> dict:
    token_tracker = get_token_tracker()
    cost_tracker = get_cost_tracker(settings)
    return {
        "success": True,
        "default_model": settings.gemini_model,
        "allowed_models": settings.get_allowed_models(),
        "priced_models": cost_tracker.configured_models(),
        "usage": token_tracker.get_summary(),
    }
