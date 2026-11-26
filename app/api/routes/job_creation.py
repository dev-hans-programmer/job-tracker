from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from app.api.dependencies.auth import current_user_dependency
from app.application.identity import Identity
from app.application.jobs import AdvanceJobStatus, CreateJob
from app.domain.jobs import NewJob
from app.infrastructure.security import TOKEN_TTL_SECONDS
from app.schemas.identity import (
    TokenResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserRegistrationRequest,
)
from app.schemas.job_creation import (
    Job,
    JobCreate,
    SpecifiedStatusProgression,
    SpecifiedStatusProgressionCreate,
)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, object]


class ErrorEnvelope(BaseModel):
    error: ErrorBody
    request_id: str


def errors(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {status: {"model": ErrorEnvelope} for status in statuses}


def create_router(
    identity: Identity, create_job: CreateJob, advance_status: AdvanceJobStatus
) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    get_current_user = current_user_dependency(identity)

    @router.post(
        "/auth/register",
        status_code=201,
        tags=["auth"],
        responses=errors(400, 401, 409, 422, 500),
    )
    async def register(body: UserRegistrationRequest) -> UserProfileResponse:
        profile = await identity.register(body.email, body.password.get_secret_value())
        return UserProfileResponse.model_validate(profile)

    @router.post(
        "/auth/login", tags=["auth"], responses=errors(400, 401, 409, 422, 500)
    )
    async def login(body: UserLoginRequest, response: Response) -> TokenResponse:
        token = await identity.login(body.email, body.password.get_secret_value())
        response.headers["Cache-Control"] = "no-store"
        return TokenResponse(access_token=token, expires_in=TOKEN_TTL_SECONDS)

    @router.post(
        "/jobs",
        status_code=201,
        tags=["jobs"],
        responses=errors(400, 401, 404, 422, 500),
        summary="Create a job application for the authenticated user",
    )
    async def create(
        body: JobCreate, owner_id: Annotated[UUID, Depends(get_current_user)]
    ) -> Job:
        job = await create_job(
            owner_id, NewJob(body.company, body.role, body.name, body.salary)
        )
        return Job.model_validate(job)

    @router.post(
        "/specified-status-progressions",
        status_code=201,
        tags=["jobs"],
        responses=errors(400, 401, 404, 409, 422, 500),
        summary="Advance an owned application's status by one step",
        description="Applied → Interview → Offer → Rejected. Rejected is terminal.",
    )
    async def advance(
        body: SpecifiedStatusProgressionCreate,
        owner_id: Annotated[UUID, Depends(get_current_user)],
    ) -> SpecifiedStatusProgression:
        progression = await advance_status(owner_id, body.job_id, body.status)
        return SpecifiedStatusProgression.model_validate(progression)

    return router
