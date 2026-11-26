from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.api.routes.job_creation import errors
from app.application.discovery import Discovery
from app.application.identity import Identity
from app.domain.discovery import (
    DEFAULT_PAGE_SIZE,
    MAX_PAGE_SIZE,
    JobFilters,
    NewInterviewRound,
    PageRequest,
)
from app.domain.errors import AuthenticationError
from app.domain.jobs import JOB_TEXT_LIMIT, JobStatus
from app.schemas.discovery import (
    JobRead,
    ProgressionRead,
    TrackingJobApplications,
    TrackingJobApplicationsCreate,
)


async def pagination(
    limit: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    after: Annotated[UUID | None, Query(description="Exclusive UUID cursor")] = None,
) -> PageRequest:
    return PageRequest(limit, after)


def set_next_cursor(response: Response, cursor: UUID | None) -> None:
    if cursor is not None:
        response.headers["X-Next-Cursor"] = str(cursor)


def create_router(identity: Identity, discovery: Discovery) -> APIRouter:
    router = APIRouter(prefix="/api/v1", tags=["jobs"])
    bearer = HTTPBearer(auto_error=False)
    failures = errors(400, 401, 404, 422, 500)
    collections = {
        **failures,
        200: {
            "headers": {
                "X-Next-Cursor": {
                    "description": (
                        "Pass as after to fetch the next page. Absent on the last page."
                    ),
                    "schema": {"type": "string", "format": "uuid"},
                }
            }
        },
    }

    async def owner(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> UUID:
        if credentials is None:
            raise AuthenticationError()
        return await identity.authenticate(credentials.credentials)

    @router.get("/jobs", responses=collections)
    async def list_jobs(
        response: Response,
        owner_id: Annotated[UUID, Depends(owner)],
        page: Annotated[PageRequest, Depends(pagination)],
        q: Annotated[str | None, Query(min_length=1, max_length=JOB_TEXT_LIMIT)] = None,
        company: Annotated[
            str | None, Query(min_length=1, max_length=JOB_TEXT_LIMIT)
        ] = None,
        status: JobStatus | None = None,
    ) -> list[JobRead]:
        result = await discovery.jobs(owner_id, JobFilters(q, company, status), page)
        set_next_cursor(response, result.next_after)
        return [JobRead.model_validate(item) for item in result.items]

    @router.get("/jobs/{id}", responses=failures)
    async def get_job(id: UUID, owner_id: Annotated[UUID, Depends(owner)]) -> JobRead:
        return JobRead.model_validate(await discovery.job(owner_id, id))

    @router.get("/specified-status-progressions", responses=collections)
    async def list_progressions(
        response: Response,
        owner_id: Annotated[UUID, Depends(owner)],
        page: Annotated[PageRequest, Depends(pagination)],
    ) -> list[ProgressionRead]:
        result = await discovery.progressions(owner_id, page)
        set_next_cursor(response, result.next_after)
        return [ProgressionRead.model_validate(item) for item in result.items]

    @router.get("/specified-status-progressions/{id}", responses=failures)
    async def get_progression(
        id: UUID, owner_id: Annotated[UUID, Depends(owner)]
    ) -> ProgressionRead:
        return ProgressionRead.model_validate(await discovery.progression(owner_id, id))

    @router.post("/tracking-job-applications", status_code=201, responses=failures)
    async def add_interview_round(
        body: TrackingJobApplicationsCreate, owner_id: Annotated[UUID, Depends(owner)]
    ) -> TrackingJobApplications:
        result = await discovery.add_round(
            owner_id, NewInterviewRound(body.job_id, body.name)
        )
        return TrackingJobApplications.model_validate(result)

    @router.get("/tracking-job-applications", responses=collections)
    async def list_interview_rounds(
        response: Response,
        owner_id: Annotated[UUID, Depends(owner)],
        page: Annotated[PageRequest, Depends(pagination)],
        job_id: UUID | None = None,
    ) -> list[TrackingJobApplications]:
        result = await discovery.rounds(owner_id, job_id, page)
        set_next_cursor(response, result.next_after)
        return [TrackingJobApplications.model_validate(item) for item in result.items]

    @router.get("/tracking-job-applications/{id}", responses=failures)
    async def get_interview_round(
        id: UUID, owner_id: Annotated[UUID, Depends(owner)]
    ) -> TrackingJobApplications:
        return TrackingJobApplications.model_validate(
            await discovery.round(owner_id, id)
        )

    return router
