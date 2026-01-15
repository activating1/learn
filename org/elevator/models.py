from dataclasses import dataclass
from enum import Enum


class State(Enum):
    IDLE = "Idle"
    MOVING = "Moving"


@dataclass
class Elevator:
    id: int
    max_limit: int
    current_floor: int
    status: State


@dataclass
class Request:
    current_floor: int
    destination_floor: int
