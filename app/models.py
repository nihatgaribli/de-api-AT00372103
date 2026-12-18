"""Request and response shapes. Pydantic checks every request body:
a wrong type or a value out of range gets 422 before any SQL runs."""
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Sensor = Literal["pm25", "temperature", "humidity"]

LIMITS = {"pm25": (0, 1000), "temperature": (-50, 60), "humidity": (0, 100)}


class StationIn(BaseModel):
    code: str = Field(min_length=3, max_length=12, examples=["QBL-01"])
    city: str = Field(min_length=2, max_length=60, examples=["Qəbələ"])
    latitude: float = Field(ge=-90, le=90, examples=[40.98])
    longitude: float = Field(ge=-180, le=180, examples=[47.85])


class Station(StationIn):
    station_id: int
    created_at: str


class ReadingIn(BaseModel):
    station_id: int = Field(gt=0, examples=[4])
    sensor: Sensor
    value: float = Field(examples=[17.3])
    measured_at: datetime = Field(examples=["2026-12-08T10:00:00Z"])

    @field_validator("value")
    @classmethod
    def finite(cls, v: float) -> float:
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError("value must be a finite number")
        return v

    @model_validator(mode="after")
    def in_range(self):
        lo, hi = LIMITS[self.sensor]
        if not lo <= self.value <= hi:
            raise ValueError(f"{self.sensor} must be between {lo} and {hi}")
        return self

    def iso_time(self) -> str:
        """Stored as UTC 'YYYY-MM-DDTHH:MM:SSZ' so that text order = time order."""
        ts = self.measured_at
        if ts.tzinfo is not None:          # e.g. +04:00 (Baku) -> UTC
            ts = ts.astimezone(timezone.utc)
        return ts.strftime("%Y-%m-%dT%H:%M:%SZ")   # a time without zone is taken as UTC


class ReadingUpdate(BaseModel):
    value: float


class Reading(BaseModel):
    reading_id: int
    station_id: int
    sensor: Sensor
    value: float
    measured_at: str


class Page(BaseModel):
    total: int
    limit: int
    offset: int
    next_offset: int | None
    items: list[Reading]


class DailyStat(BaseModel):
    station_id: int
    city: str
    sensor: str
    day: str
    n: int
    avg: float
    min: float
    max: float
    hours_over_limit: int | None = None
