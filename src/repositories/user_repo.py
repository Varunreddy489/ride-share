from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.models.user import User

from src.schemas.user import UserRegister, UserResponse


class UserRepository:
    def __init__(self, session: AsyncSession):
        """Initialize the repository with a database session."""
        self.session = session

    async def create_user(self, payload: UserRegister) -> UserResponse:
        """Persist a user and return its validated response."""
        # Logic to create a new user in the database
        user_data = payload.model_dump()

        user = User(**user_data)

        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)

        response = UserResponse.model_validate(user)
        await self.session.commit()
        return response

    async def get_user_by_email(self, email: str) -> User | None:
        """Find a user by email or return None."""
        result = await self.session.execute(select(User).where(User.email == email))

        return result.scalar_one_or_none()
