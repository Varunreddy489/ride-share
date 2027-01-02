from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.vehicle import Vehicle


class VehicleRepository:
    def __init__(self, session: AsyncSession):
        """Initialize the repository with a database session."""
        self.session = session

    async def create_vehicle(self, vehicle: Vehicle) -> Vehicle | None:
        """Insert a vehicle unless its number plate is already registered."""
        statement = (
            insert(Vehicle)
            .values(
                driver_id=vehicle.driver_id,
                number_plate=vehicle.number_plate,
                make=vehicle.make,
                model=vehicle.model,
                seats=vehicle.seats,
                category=vehicle.category,
                is_active=vehicle.is_active,
            )
            .on_conflict_do_nothing(index_elements=[Vehicle.number_plate])
            .returning(Vehicle)
        )
        result = await self.session.execute(statement)
        return result.scalar_one_or_none()
