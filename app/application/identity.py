from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from app.domain.errors import AuthenticationError, ResourceAlreadyExistsError


@dataclass(frozen=True, slots=True)
class UserProfile:
    id: UUID
    email: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class Credentials:
    user_id: UUID
    password_hash: str


class IdentityStore(Protocol):
    async def register(self, email: str, password_hash: str) -> UserProfile | None: ...

    async def credentials(self, email: str) -> Credentials | None: ...

    async def exists(self, user_id: UUID) -> bool: ...


class Passwords(Protocol):
    async def hash(self, password: str) -> str: ...

    async def verify(self, password: str, encoded: str | None) -> bool: ...


class Tokens(Protocol):
    def issue(self, user_id: UUID) -> str: ...

    def subject(self, token: str) -> UUID: ...


class Identity:
    def __init__(
        self, store: IdentityStore, passwords: Passwords, tokens: Tokens
    ) -> None:
        self.store = store
        self.passwords = passwords
        self.tokens = tokens

    async def register(self, email: str, password: str) -> UserProfile:
        encoded = await self.passwords.hash(password)
        user = await self.store.register(email, encoded)
        if user is None:
            raise ResourceAlreadyExistsError()
        return user

    async def login(self, email: str, password: str) -> str:
        credentials = await self.store.credentials(email)
        valid = await self.passwords.verify(
            password, credentials.password_hash if credentials else None
        )
        if not valid or credentials is None:
            raise AuthenticationError()
        return self.tokens.issue(credentials.user_id)

    async def authenticate(self, token: str) -> UUID:
        subject = self.tokens.subject(token)
        if not await self.store.exists(subject):
            raise AuthenticationError()
        return subject
