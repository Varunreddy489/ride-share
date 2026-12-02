from fastapi import APIRouter, Depends, Header, Response, status

from src.api.deps import CurrentAuthenticatedUser
from src.controller.auth import AuthController
from src.schemas.user import (
    RefreshTokenRequest,
    UserAuthResponse,
    UserLogin,
    UserResponse,
)
from src.utils.db_manager import get_db_session

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", status_code=status.HTTP_200_OK, response_model=UserResponse)
async def me(
    authenticated_user: CurrentAuthenticatedUser, session=Depends(get_db_session)
):
    """Return the profile of the authenticated user."""
    return await AuthController(session).get_me(authenticated_user.user_id)


@router.post("/login", status_code=status.HTTP_200_OK, response_model=UserAuthResponse)
async def login(
    payload: UserLogin,
    client_user_agent: str | None = Header(default=None, alias="User-Agent"),
    session=Depends(get_db_session),
):
    """Verify credentials and return an access and refresh token pair."""
    return await AuthController(session).login(payload, client_user_agent)


@router.post(
    "/refresh", status_code=status.HTTP_200_OK, response_model=UserAuthResponse
)
async def refresh(
    payload: RefreshTokenRequest,
    client_user_agent: str | None = Header(default=None, alias="User-Agent"),
    session=Depends(get_db_session),
):
    """Rotate a refresh token and return a new token pair."""
    return await AuthController(session).refresh(
        payload.refresh_token, client_user_agent
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshTokenRequest, session=Depends(get_db_session)):
    """Revoke the session that a refresh token belongs to."""
    await AuthController(session).logout(payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
