from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class VehicleType(Enum):
    CAR = "Car"
    BIKE = "Bike"
    TRUCK = "Truck"


class SpotStatus(Enum):
    FREE = "Free"
    BOOKED = "Booked"


class Spot(BaseModel):
    id: int
    level: int
    vehicle_type: VehicleType
    status: SpotStatus


class ParkingLot(BaseModel):
    spots: list[Spot]


class User(BaseModel):
    id: int
    name: str


class BookingStatus(Enum):
    PAYMENT_PENDING = "Payment Pending"
    ACTIVE = "Active"
    COMPLETED = "Completed"


class Booking(BaseModel):
    id: int
    spot: Spot
    user: User
    amount: int
    created_at: datetime
    end_at: Optional[datetime] = None
    status: BookingStatus


class Payment(BaseModel):
    uuid: UUID
    booking: Booking
    amount: int