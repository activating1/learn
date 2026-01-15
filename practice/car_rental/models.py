"""
Car rental System
Ask yourself
1. System support multiple types of vehicles (Hatchback, sedan..)
2. User can search vehicle based on different strategy
3. Rent Calculation strategies should again be configurable, so if we intrdroduce a new strategy we dont have to modify exisitng code.
4. System support multiple payment methods
5. there are different branches and each branch has its inventory.
6. Handle concurrency while booking a vehicle.

"""
from pydantic import BaseModel, Field
from typing import ClassVar
from itertools import count
from enum import Enum

class VehicleType(Enum):

class Vehicle(BaseModel):
    _id_counter: ClassVar[count] = count(1)
    id: int = Field(default_factory=lambda : next(Vehicle._id_counter))

