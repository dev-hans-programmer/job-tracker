"""Process liveness, independent of external dependencies."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel


class LivenessResponse(BaseModel):
    status: Literal["ok"] = "ok"


def create_router() -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get("/health/live", summary="Check process liveness")
    async def liveness() -> LivenessResponse:
        return LivenessResponse()

    return router
