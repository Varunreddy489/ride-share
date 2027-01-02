from sqlalchemy.ext.asyncio import AsyncSession

from src.enums import DriverAvailability, UserRole, UserStatus
from src.exceptions import (
    AuthenticationException,
    DuplicateResourceException,
    ForbiddenException,
)
from src.models.driver import Driver
from src.models.vehicle import Vehicle
from src.repositories.driver_repo import DriverRepository
from src.repositories.user_repo import UserRepository
from src.repositories.vehicle_repo import VehicleRepository
from src.schemas.auth import AuthenticatedUser
from src.schemas.driver import (
    DriverRegistrationResponse,
    RegisterDriver,
    RegisterVehicle,
    VehicleRegistrationResponse,
)


class DriverController:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.driver_repo = DriverRepository(session)
        self.user_repo = UserRepository(session)
        self.vehicle_repo = VehicleRepository(session)

    async def create_driver(
        self, payload: RegisterDriver, authenticated_user: AuthenticatedUser
    ) -> DriverRegistrationResponse:
        """Create a driver profile and promote its existing user account."""
        user = await self.user_repo.get_user_by_id_for_update(
            authenticated_user.user_id
        )
        if user is None:
            raise AuthenticationException("Invalid or expired token")
        if user.status != UserStatus.ACTIVE:
            raise ForbiddenException("Account is not active")
        if user.role != UserRole.USER:
            raise DuplicateResourceException("User is already registered as a driver")
        if await self.driver_repo.get_by_user_id(user.id) is not None:
            raise DuplicateResourceException("Driver profile already exists")

        user.role = UserRole.DRIVER
        driver = await self.driver_repo.create_driver(
            Driver(
                user_id=user.id,
                city_code=payload.city_code,
                license_number=payload.license_number,
                availability=DriverAvailability.INACTIVE,
            )
        )
        if driver is None:
            raise DuplicateResourceException("License number is already registered")

        await self.session.commit()
        return DriverRegistrationResponse(
            user_id=driver.user_id,
            role=user.role,
            city_code=driver.city_code,
            license_number=driver.license_number,
            availability=driver.availability,
        )

    async def register_vehicle(
        self, payload: RegisterVehicle, authenticated_user: AuthenticatedUser
    ) -> VehicleRegistrationResponse:
        """Register a vehicle for the authenticated driver's profile."""
        user = await self.user_repo.get_user_by_id_for_update(
            authenticated_user.user_id
        )
        if user is None:
            raise AuthenticationException("Invalid or expired token")
        if user.status != UserStatus.ACTIVE:
            raise ForbiddenException("Account is not active")
        if user.role != UserRole.DRIVER:
            raise ForbiddenException("Driver account is required")
        if await self.driver_repo.get_by_user_id(user.id) is None:
            raise ForbiddenException("Driver profile is required")

        vehicle = await self.vehicle_repo.create_vehicle(
            Vehicle(
                driver_id=user.id,
                number_plate=payload.number_plate,
                make=payload.make,
                model=payload.model,
                seats=payload.seats,
                category=payload.category,
                is_active=False,
            )
        )
        if vehicle is None:
            raise DuplicateResourceException(
                "Vehicle number plate is already registered"
            )

        await self.session.commit()
        return VehicleRegistrationResponse(
            id=vehicle.id,
            driver_id=vehicle.driver_id,
            number_plate=vehicle.number_plate,
            make=vehicle.make,
            model=vehicle.model,
            seats=vehicle.seats,
            category=vehicle.category,
            is_active=vehicle.is_active,
        )
