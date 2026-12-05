from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_validator


Category = Literal["umbrella", "electronics", "card", "clothing", "books", "other"]
PostType = Literal["found", "lost"]
PostStatus = Literal["pending_claim", "pending_handover", "returned", "searching", "resolved"]


def utc_timestamp(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


UTCTimestamp = Annotated[datetime, AfterValidator(utc_timestamp)]


class Login(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=32)]
    password: Annotated[str, Field(min_length=1, max_length=128)]


class Token(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"


class User(BaseModel):
    id: int
    username: str
    display_name: str


class PostFields(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: Annotated[str, Field(min_length=1, max_length=80)]
    category: Category
    campus: Annotated[str, Field(min_length=1, max_length=50)]
    building: Annotated[str, Field(min_length=1, max_length=60)]
    location_detail: Annotated[str, Field(min_length=1, max_length=120)]
    occurred_on: Annotated[date, Field(ge=date(1000, 1, 1))]
    description: Annotated[str, Field(min_length=1, max_length=1000)]


class CreatePost(PostFields):
    model_config = ConfigDict(extra="forbid")
    type: PostType = "found"

    @field_validator("occurred_on", mode="before")
    @classmethod
    def require_date_string(cls, value):
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError("日期须为 YYYY-MM-DD")
        parsed_date = date.fromisoformat(value)
        if value != parsed_date.isoformat():
            raise ValueError("日期须为 YYYY-MM-DD")
        return parsed_date


class Post(PostFields):
    id: int
    type: PostType
    status: PostStatus
    publisher_id: int
    publisher_name: str
    created_at: UTCTimestamp


class PostPage(BaseModel):
    items: list[Post]
    has_more: bool


class Notification(BaseModel):
    id: int
    lost_post_id: int
    lost_title: str
    found_post_id: int
    found_title: str
    is_read: bool
    created_at: UTCTimestamp
