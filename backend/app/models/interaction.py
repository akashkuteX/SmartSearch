from datetime import datetime, timezone
from enum import Enum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class InteractionType(str, Enum):
    IMPRESSION = "impression"
    CLICK = "click"
    WISHLIST = "wishlist"
    ADD_TO_CART = "add_to_cart"
    PURCHASE = "purchase"


INTERACTION_WEIGHTS = {
    InteractionType.IMPRESSION: 0.1,
    InteractionType.CLICK: 1.0,
    InteractionType.WISHLIST: 2.0,
    InteractionType.ADD_TO_CART: 3.0,
    InteractionType.PURCHASE: 5.0,
}


class InteractionEvent(BaseModel):

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    schema_version: Literal[1] = 1

    user_id: str = Field(min_length=1, max_length=128)
    product_id: UUID
    event_type: InteractionType

    occurred_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("User ID cannot be blank")

        return value

    @property
    def weight(self) -> float:
        return INTERACTION_WEIGHTS[self.event_type]


class InteractionRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    event_id: UUID = Field(default_factory=uuid4)
    user_id: str = Field(min_length=1, max_length=128)
    product_id: UUID
    event_type: InteractionType

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("User ID cannot be blank")

        return value


class InteractionResponse(BaseModel):

    event_id: UUID
    status: Literal["accepted"] = "accepted"