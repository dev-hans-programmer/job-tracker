from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.routes.job_creation import errors
from app.application.dashboard import GetDashboard
from app.application.identity import Identity
from app.domain.errors import AuthenticationError
from app.schemas.dashboard import DashboardResponse


def create_router(identity: Identity, get_dashboard: GetDashboard) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["dashboard"])
    bearer = HTTPBearer(auto_error=False)

    async def owner(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> UUID:
        if credentials is None:
            raise AuthenticationError()
        return await identity.authenticate(credentials.credentials)

    @router.get(
        "/dashboard",
        summary="Get application counts for the authenticated user",
        responses=errors(401, 500),
    )
    async def dashboard(
        response: Response, owner_id: Annotated[UUID, Depends(owner)]
    ) -> DashboardResponse:
        result = DashboardResponse.model_validate(await get_dashboard(owner_id))
        response.headers["Cache-Control"] = "private, no-store"
        return result

    return router
