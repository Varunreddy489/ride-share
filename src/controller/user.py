from sqlalchemy.ext.asyncio import AsyncSession

from src.enums import UserRole
from src.exceptions import DuplicateResourceException
from src.models.user import User
from src.repositories.user_repo import UserRepository
from src.schemas.user import UserRegister, UserResponse
from src.utils.user_utils import AuthUserUtils


class UserController:
    def __init__(self, session: AsyncSession):
        """Initialize user authentication and repository access."""
        self.session = session
        self.auth_utils = AuthUserUtils()
        self.user_repo = UserRepository(session)

    async def create_user(self, payload: UserRegister) -> UserResponse:
        """Hash the password and create a user."""
        await self._check_unique_fields(payload.email, payload.phone_number)
        hashed_password = self.auth_utils.hash_password(payload.password_hash)

        if not payload.role:
            payload.role = UserRole.USER

        if payload.role != UserRole.USER:
            raise Exception(
                "Only users with role 'USER' can be created through this endpoint."
            )

        updated_payload = payload.model_copy(update={"password_hash": hashed_password})

        user = await self.user_repo.create_user(User(**updated_payload.model_dump()))
        if user is None:
            raise RuntimeError("User insertion failed due to a unique constraint")

        response = UserResponse.model_validate(user)
        await self.session.commit()
        return response

    async def _check_unique_fields(self, email: str, phone_number: str) -> None:
        """Reject email addresses or phone numbers that are already registered."""
        if await self.user_repo.get_user_by_email(email):
            raise DuplicateResourceException("Email is already registered")
        if await self.user_repo.get_user_by_phone_number(phone_number):
            raise DuplicateResourceException("Phone number is already registered")
