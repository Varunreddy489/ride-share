from fastapi import APIRouter, status, Depends

from src.schemas.user import UserLogin, UserResponse, UserRegister
from src.controller.user import UserController
from src.utils.db_manager import get_db_session

router = APIRouter(prefix="/user", tags=["user"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=UserResponse)
async def create_user(payload: UserRegister, session=Depends(get_db_session)):
    """Create a user from the registration payload."""
    user_controller = UserController(session)
    return await user_controller.create_user(payload)


@router.post("/login", status_code=status.HTTP_200_OK, response_model=UserResponse)
async def login_user(payload: UserLogin, session=Depends(get_db_session)):
    """Verify login credentials and return the user."""
    user_controller = UserController(session)
    return await user_controller.login_user(payload)
