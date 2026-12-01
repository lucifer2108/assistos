from pydantic import BaseModel, Field
from typing import Any
import uuid


class PostBase(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    content: str


class PostCreate(PostBase):
    pass


class CreatorDetails(BaseModel):
    id: uuid.UUID
    username: str


class PostResponse(PostBase):
    id: uuid.UUID
    owner_id: uuid.UUID
    creator: CreatorDetails | dict[str, Any]
