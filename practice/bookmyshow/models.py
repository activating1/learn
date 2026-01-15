"""
Movie Booking System

Extensible -> We should ask those questions here, which talks about extending the system without modifying the system.

what are the types of seat available in the system?
(Regular, Recliner, VIP, system can support more type of seats)

what types of payment are supported in the system?
card, upi, paypal, more types of payment

Dynamic -> Operations that we allow to our customers/vendore
- System should allow adding a new screen
- system should add seats of different types.

- Customer search for a movie, he gets to see a list of all theaters with all showss.
- Customer can click on a show to see all seats with their status
- Customer click on a seat and book it.
- Customer can see all of his bookings
- Customer can register himself

High Traffic
- No seat should be booked twice.
- failed payment ttl releases lock on seats.
"""
import abc

from pydantic import BaseModel, Field
from typing import ClassVar, Counter
from itertools import count
from uuid import uuid4


class User(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    name: str


class SeatType:
    REGULAR = "Regular"
    RECLINER = "Recliner"


class SeatStatus(Enum):
    CONFIRM = "Confirm"
    AVAILABLE = "Available"
    LOCKED = "Locked"


class Seat(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    type: SeatType
    status: SeatStatus
    screen: Screen


class Screen(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    seats: list[Seat]
    theater: Theater


class Theater(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    screens: list[Screen]
    location: str


class Movie(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    name: str
    duration: str

    def __hash__(self):
        return hash(self.id)


class Show(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    theater: Theater
    screen: Screen
    movie: Movie
    start_time: datetime

    @property
    def show_date(self):
        return self.start_time.date()

    def __hash__(self):
        return hash(self.id)

class BookingStatus(Enum):
    CREATED = "Created"
    CONFIRMED = "Confirmed"
    FAILED = "Failed"
    IN_PROGRESS = "In progress"


class Booking(BaseModel):
    id: Field(default_factory=lambda: uuid4())
    user: User
    show: Show
    seat: Seat
    status: BookingStatus
    amount: int




"""
Flow to support
 - Sequential
 - Parallel

Components
 - Code Block (Input, Output, Receipe Id, Global Context)
 - 
Airflow

- Recipe
 - Code Block
 - 

Orchestrator
- Connections
 - Manages connections of all integrations

- BaseComponent

- StandardComponent - Dont need connection
  - Actions

- IntegrationComponent
    - Actions

Orchestrator
Flow
- FlowItem
 - Component
 - Output- [Flow Item1, Flow Item2] it means parallel
 - Output = [Flow Item1] it means sequential
 
"""