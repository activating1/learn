import threading

from pydantic import BaseModel, Field, ConfigDict

from uuid import uuid4
from enum import Enum
from queue import Queue


class UniqueIndexModel(BaseModel):
    id: uuid4 = Field(default_factory=uuid4)


class Direction(Enum):
    IDLE = "Idle"
    UP = "Up"
    DOWN = "Down"


class Elevator(UniqueIndexModel):
    name: str
    current_position: int = 0  # standing at base floor
    direction: Direction = Direction.IDLE
    destination_floors: list[int] = []
    locks_list: list = Field(default_factory=lambda: [threading.Condition()])

    def check_if_current_position_is_in_destination_floors(self):
        return self.current_position in self.destination_floors

    @property
    def condition(self):
        return self.locks_list[0]

    @property
    def lift_current_direction(self):
        if not self.destination_floors:
            return Direction.IDLE

        if len(self.destination_floors) == 1 and self.destination_floors[0] == self.current_position:
            return Direction.IDLE

        return Direction.UP if self.destination_floors[0] > self.current_position else Direction.DOWN


class Request(UniqueIndexModel):
    destination: int
    start: int
