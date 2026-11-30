from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import Field, BaseModel, ConfigDict

from src.enums import UserRole


class UserRegister(BaseModel):
    email: str = Field(..., description="Email address")
    phone_number: str = Field(..., description="Phone number")
    password_hash: str = Field(..., description="Password")
    full_name: str = Field(..., description="Full name")
    role: Optional[UserRole] = Field(..., description="User's role")


class UserLogin(BaseModel):
    email: str = Field(..., description="Email address")
    password_hash: str = Field(..., description="Password")


class UserAuthResponse(BaseModel):
    access_token: str = Field(..., description="Access token")
    refresh_token: Optional[str] = Field(None, description="Refresh token")
    token_type: str = Field(..., description="Token type")


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(..., description="User ID")
    email: str | None = Field(..., description="Email address")
    phone_number: str | None = Field(..., description="Phone number")
    full_name: str = Field(..., description="Full name")
    role: UserRole = Field(..., description="User's role")
    created_datetime: datetime = Field(..., description="User creation datetime")
    updated_datetime: datetime = Field(..., description="User last update datetime")
