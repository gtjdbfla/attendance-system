import datetime as dt

from pydantic import BaseModel, ConfigDict


class PersonOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: dt.datetime


class EnrollRequest(BaseModel):
    name: str
    shots: int = 3


class AttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    person_id: int
    name: str
    score: float
    checked_at: dt.datetime
    checked_out_at: dt.datetime | None = None


class AttendanceCheckResult(BaseModel):
    success: bool
    message: str
    name: str | None = None
    score: float | None = None
    already_checked_in: bool = False
    work_duration: str | None = None
