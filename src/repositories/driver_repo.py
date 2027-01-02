import uuid

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.driver import Driver


class DriverRepository:
    def __init__(self, session: AsyncSession):
        """Initialize the repository with a database session."""
        self.session = session

    async def get_by_user_id(self, user_id: uuid.UUID) -> Driver | None:
        """Find a driver profile by its owning user ID."""
        result = await self.session.execute(
            select(Driver).where(Driver.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def create_driver(self, driver: Driver) -> Driver | None:
        """Insert a driver unless its license number is already registered."""
        statement = (
            insert(Driver)
            .values(
                user_id=driver.user_id,
                city_code=driver.city_code,
                license_number=driver.license_number,
                availability=driver.availability,
            )
            .on_conflict_do_nothing(index_elements=[Driver.license_number])
            .returning(Driver)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
