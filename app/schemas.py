from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class AmbulanceStatus(StrEnum):
    available = "available"
    on_mission = "on_mission"
    maintenance = "maintenance"


class AmbulanceCreate(BaseModel):
    code: str = Field(min_length=1, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    status: AmbulanceStatus
    zone: str = Field(min_length=1, max_length=100)


class Ambulance(AmbulanceCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
