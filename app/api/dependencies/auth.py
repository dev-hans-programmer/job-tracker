from collections.abc import Awaitable, Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.application.identity import Identity
from app.domain.errors import AuthenticationError


def current_user_dependency(identity: Identity) -> Callable[..., Awaitable[UUID]]:
    bearer = HTTPBearer(auto_error=False)

    async def get_current_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> UUID:
        if credentials is None:
            raise AuthenticationError()
        return await identity.authenticate(credentials.credentials)

    return get_current_user
