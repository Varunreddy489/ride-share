from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import CurrentAuthenticatedUser
from src.controller.driver import DriverController
from src.schemas.driver import (
    DriverRegistrationResponse,
    RegisterDriver,
    RegisterVehicle,
    VehicleRegistrationResponse,
)
from src.utils.db_manager import get_db_session


router = APIRouter(prefix="/driver", tags=["driver"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DriverRegistrationResponse,
)
async def create_driver(
    payload: RegisterDriver,
    authenticated_user: CurrentAuthenticatedUser,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> DriverRegistrationResponse:
    """Create a driver from the registration payload."""
    return await DriverController(session).create_driver(payload, authenticated_user)


@router.post(
    "/vehicles",
    status_code=status.HTTP_201_CREATED,
    response_model=VehicleRegistrationResponse,
)
async def register_vehicle(
    payload: RegisterVehicle,
    authenticated_user: CurrentAuthenticatedUser,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> VehicleRegistrationResponse:
    """Register a vehicle for the authenticated driver."""
    return await DriverController(session).register_vehicle(payload, authenticated_user)
