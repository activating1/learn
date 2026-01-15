from pydantic import BaseModel, Field
from typing import ClassVar
from itertools import count
from datetime import datetime, date
from enum import Enum


class BookingStatus(Enum):
    CANCELLED = "Cancelled"
    CONFIRM = "Confirm"
    WAITING = "Waiting"


class Doctor(BaseModel):
    _id_counter: ClassVar[count] = count(1)
    id: int = Field(default_factory=lambda: next(Doctor._id_counter))

    name: str
    speciality: str
    rating_sum: float
    rating_num: int

    @property
    def rating(self):
        return self.rating_sum/self.rating_num if self.rating_num else 0

    def __hash__(self):
        return self.id


class Patient(BaseModel):
    _id_counter: ClassVar[count] = count(1)
    id: int = Field(default_factory=lambda: next(Patient._id_counter))
    name: str

    def __hash__(self):
        return self.id


class AvailabilitySlot(BaseModel):
    _id_counter: ClassVar[count] = count(1)
    id: int = Field(default_factory=lambda: next(AvailabilitySlot._id_counter))
    doctor: Doctor
    day: date
    slot: str  # 30mins from then


class Booking(BaseModel):
    _id_counter: ClassVar[count] = count(1)
    id: int = Field(default_factory=lambda: next(Booking._id_counter))

    patient: Patient
    doctor: Doctor
    day: date
    slot: datetime  # 30mins from then
    status: BookingStatus

