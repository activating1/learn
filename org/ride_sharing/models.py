"""
The ride sharing service should allow passengers to request rides and drivers to accept and fulfill those ride requests.
Passengers should be able to specify their pickup location, destination, and desired ride type (e.g., regular, premium).
Drivers should be able to see available ride requests and choose to accept or decline them.
The system should match ride requests with available drivers based on proximity and other factors.
The system should calculate the fare for each ride based on distance, time, and ride type.
The system should handle payments and process transactions between passengers and drivers.
The system should provide real-time tracking of ongoing rides and notify passengers and drivers about ride status updates.
The system should handle concurrent requests and ensure data consistency.

"""
from datetime import datetime
from enum import Enum
from math import sqrt

from pydantic import BaseModel


class Coordinate(BaseModel):
    x: int
    y: int


class DriverStatus(Enum):
    IDLE = "Idle"
    PICKING_PASSENGER= "Picking PAssenger"
    RIDING = "RIDING"


class Driver(BaseModel):
    id: int
    name: str
    current_location: Coordinate
    status: DriverStatus


class User(BaseModel):
    id: int
    name: str
    current_location: Coordinate


class RideRequestStatus(Enum):
    REQUESTED = "Requested"
    CANCELLED = "Cancelled"
    ACCEPTED_BY_DRIVER = "Accepted"


class RideStatus(Enum):
    RIDE_ACCEPTED = "Ride Accepted"
    RIDE_CANCELLED = "Ride Cancelled"
    RIDE_VERIFIED = "Ride Verified"
    RIDE_STARTED = "Ride Started"
    RIDE_COMPLETED = "Ride Completed"


class PaymentMethod(Enum):
    CARD = "Card"
    CASH = "Cash"


class RideType(Enum):
    REGULAR = "Regular"
    PREMIUM = "Premium"


class RideRequest(BaseModel):
    id: int
    pickup: Coordinate
    destination: Coordinate
    ride_type: RideType
    passenger: User
    status: RideRequestStatus
    payment_method: PaymentMethod
    created_at: datetime

    @property
    def distance(self):
        return sqrt(pow(self.pickup.x-self.destination.x, 2) + (pow(self.pickup.y-self.destination.y, 2)))


class Ride(BaseModel):
    id: int
    ride_request: RideRequest
    driver: Driver
    amount: float
    status: RideStatus
    created_at: datetime
