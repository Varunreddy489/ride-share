from sqlalchemy.ext.asyncio import AsyncSession

from src.exceptions import ResourceNotFoundException, AuthenticationException
from src.schemas.user import UserLogin
from src.enums import UserRole
from src.repositories.user_repo import UserRepository
from src.schemas.user import UserRegister, UserResponse
from src.utils.user_utils import AuthUserUtils


class UserController:
    def __init__(self, session: AsyncSession):
        """Initialize user authentication and repository access."""
        self.auth_utils = AuthUserUtils()
        self.user_repo = UserRepository(session)

    async def create_user(self, payload: UserRegister) -> UserResponse:
        """Hash the password and create a user."""

        hashed_password = self.auth_utils.hash_password(payload.password_hash)

        if not payload.role:
            payload.role = UserRole.USER

        updated_payload = payload.model_copy(update={"password_hash": hashed_password})

        return await self.user_repo.create_user(updated_payload)

    async def login_user(self, payload: UserLogin) -> UserResponse:
        """Verify user credentials and return the user response."""

        user = await self.user_repo.get_user_by_email(payload.email)

        if user is None:
            raise ResourceNotFoundException(
                f"User with email {payload.email} not found"
            )

        if not user.password_hash or not self.auth_utils.verify_password(
            user.password_hash, payload.password_hash
        ):
            raise AuthenticationException(
                f"Invalid password for user with email {payload.email}"
            )

        return UserResponse.model_validate(user)
