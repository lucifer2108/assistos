from pydantic import BaseModel, Field
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Any
import uuid

try:
    from pydantic import EmailStr
    # Probe if email_validator is installed
    import email_validator  # noqa: F401
except ImportError:
    EmailStr = str  # type: ignore

try:
    from pydantic import ConfigDict, field_serializer
    _PYDANTIC_V2 = True
except ImportError:
    _PYDANTIC_V2 = False


class UserBase(BaseModel):
    if _PYDANTIC_V2:
        model_config = ConfigDict(populate_by_name=True)

    first_name: str = Field(min_length=1, max_length=128)
    username: str = Field(min_length=1, max_length=128)
    email: EmailStr


class UserCreate(UserBase):
    password: str = Field(min_length=8)
    age: int = Field(ge=18)
    role: str = Field(default="operator")


class UserResponse(UserBase):
    id: uuid.UUID
    created_at: datetime
    is_active: bool
    age: int
    role: str = "operator"

    if _PYDANTIC_V2:
        @field_serializer("created_at", when_used="json", check_fields=False)
        def serialize_datetime(self, value: Any) -> Any:
            if isinstance(value, datetime):
                if value.tzinfo is None:
                    value = value.replace(tzinfo=ZoneInfo("UTC"))
                return value.strftime("%Y-%m-%dT%H:%M:%S%z")
            return value
