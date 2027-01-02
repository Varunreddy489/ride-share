import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.enums import DriverAvailability, UserRole, VehicleCategory


class RegisterDriver(BaseModel):
    model_config = ConfigDict(extra="forbid")

    city_code: str = Field(min_length=1, max_length=32)
    license_number: str = Field(min_length=1, max_length=64)

    @field_validator("city_code", "license_number")
    @classmethod
    def _strip_required_text(cls, value: str) -> str:
        """Trim identifiers and reject whitespace-only values."""
        value = value.strip()
        if not value:
            raise ValueError("Field must not be blank")
        return value


class DriverRegistrationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: uuid.UUID
    role: UserRole
    city_code: str
    license_number: str
    availability: DriverAvailability


class RegisterVehicle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number_plate: str = Field(min_length=1, max_length=20)
    make: str = Field(min_length=1, max_length=64)
    model: str = Field(min_length=1, max_length=64)
    seats: int = Field(default=4, ge=1, le=8)
    category: VehicleCategory

    @field_validator("number_plate", "make", "model")
    @classmethod
    def _strip_required_text(cls, value: str) -> str:
        """Trim vehicle details and reject whitespace-only values."""
        value = value.strip()
        if not value:
            raise ValueError("Field must not be blank")
        return value

    @field_validator("number_plate")
    @classmethod
    def _normalize_number_plate(cls, value: str) -> str:
        """Normalize plate casing to avoid case-only duplicate entries."""
        return value.upper()


class VehicleRegistrationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: uuid.UUID
    driver_id: uuid.UUID
    number_plate: str
    make: str
    model: str
    seats: int
    category: VehicleCategory
    is_active: bool
