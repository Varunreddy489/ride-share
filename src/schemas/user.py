from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field, BaseModel, ConfigDict, field_validator

from src.enums import UserRole
from src.utils.validators import (
    normalize_email,
    normalize_full_name,
    normalize_phone,
    validate_password_policy,
)


class UserRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., description="Email address")
    phone_number: str = Field(..., description="Phone number in E.164 format")
    password_hash: str = Field(..., description="Password")
    full_name: str = Field(..., description="Full name")
    role: Optional[UserRole] = Field(None, description="User's role")

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        """Normalize the email address."""
        return normalize_email(value)

    @field_validator("phone_number")
    @classmethod
    def _validate_phone_number(cls, value: str) -> str:
        """Normalize the phone number to E.164."""
        return normalize_phone(value)

    @field_validator("password_hash")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        """Enforce the password policy."""
        return validate_password_policy(value)

    @field_validator("full_name")
    @classmethod
    def _validate_full_name(cls, value: str) -> str:
        """Trim the full name and check its length."""
        return normalize_full_name(value)


class UserLogin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(..., description="Email address")
    password_hash: str = Field(
        ..., min_length=1, max_length=128, description="Password"
    )

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        """Normalize the email address."""
        return normalize_email(value)


class UserAuthResponse(BaseModel):
    access_token: str = Field(..., description="Access token")
    refresh_token: str = Field(..., description="Refresh token")
    token_type: str = Field("Bearer", description="Token type")
    expires_in: int = Field(..., description="Access token lifetime in seconds")
    refresh_expires_in: int = Field(
        ..., description="Refresh token lifetime in seconds"
    )


class RefreshTokenRequest(BaseModel):
    refresh_token: str = Field(..., description="Refresh token")


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="User ID")
    email: str | None = Field(..., description="Email address")
    phone_number: str | None = Field(..., description="Phone number")
    full_name: str = Field(..., description="Full name")
    role: UserRole = Field(..., description="User's role")
    created_datetime: datetime = Field(..., description="User creation datetime")
    updated_datetime: datetime = Field(..., description="User last update datetime")
