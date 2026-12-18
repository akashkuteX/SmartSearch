from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)


class UserProfile(BaseModel):

    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(min_length=1, max_length=128)

    category_affinity: dict[str, float] = Field(
        default_factory=dict
    )

    brand_affinity: dict[str, float] = Field(
        default_factory=dict
    )

    preferred_price: float | None = Field(
        default=None, ge=0
    )

    interaction_count: int = Field(default=0, ge=0)

    updated_at: AwareDatetime

    @property
    def is_cold_start(self) -> bool:
        return self.interaction_count == 0