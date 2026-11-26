from uuid import UUID

from sqlalchemy.dialects.postgresql import insert

from app.application.identity import Credentials, UserProfile
from app.infrastructure.database.models import UserRecord
from app.infrastructure.database.runtime import Database
from app.infrastructure.repositories.records import UserRepository


class SqlIdentityStore:
    def __init__(self, database: Database) -> None:
        self.database = database

    async def register(self, email: str, password_hash: str) -> UserProfile | None:
        statement = (
            insert(UserRecord)
            .values(email=email, password_hash=password_hash)
            .on_conflict_do_nothing(index_elements=[UserRecord.email])
            .returning(UserRecord)
        )
        async with self.database.transaction() as session:
            user = await session.scalar(statement)
            if user is None:
                return None
            return UserProfile(user.id, user.email, user.created_at, user.updated_at)

    async def credentials(self, email: str) -> Credentials | None:
        async with self.database.transaction() as session:
            user = await UserRepository(session).for_authentication(email)
            return Credentials(user.id, user.password_hash) if user else None

    async def exists(self, user_id: UUID) -> bool:
        async with self.database.transaction() as session:
            return await UserRepository(session).get(user_id) is not None
