import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User


class UserRepository:
    def __init__(self, session: AsyncSession):
        """Initialize the repository with a database session."""
        self.session = session

    async def create_user(self, user: User) -> User | None:
        """Insert a user unless a unique constraint conflicts."""
        statement = (
            insert(User)
            .values(
                email=user.email,
                phone_number=user.phone_number,
                password_hash=user.password_hash,
                full_name=user.full_name,
                role=user.role,
            )
            .on_conflict_do_nothing()
            .returning(User)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()

    async def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        """Find a user by ID or return None."""
        result = await self.session.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_user_by_id_for_update(self, user_id: uuid.UUID) -> User | None:
        """Find and lock a user row for an atomic account transition."""
        result = await self.session.execute(
            select(User).where(User.id == user_id).with_for_update()
        )
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> User | None:
        """Find a user by email or return None."""
        result = await self.session.execute(select(User).where(User.email == email))

        return result.scalar_one_or_none()

    async def get_user_by_phone_number(self, phone_number: str) -> User | None:
        """Find a user by phone number or return None."""
        result = await self.session.execute(
            select(User).where(User.phone_number == phone_number)
        )
        return result.scalar_one_or_none()
