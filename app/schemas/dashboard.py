from pydantic import BaseModel, ConfigDict, NonNegativeInt


class DashboardResponse(BaseModel):
    """Owned applications, grouped by current status rather than status history."""

    model_config = ConfigDict(from_attributes=True)

    total: NonNegativeInt
    applied: NonNegativeInt
    interview: NonNegativeInt
    offer: NonNegativeInt
    rejected: NonNegativeInt
