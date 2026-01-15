"""
User
- id
- name
- calender

Meeting
- id
- name
- host
- participant


Room
- id
- capacity

"""
from pydantic import BaseModel


class User(BaseModel):
    id: int
    name: str
    calender: "Calender"


class Room(BaseModel):
    id: int
    capacity: int


class Meeting(BaseModel):
    id: int
    name: str
    host: User
    from_time: datetime
    to_time: datetime
    participant: list[User]
    room: Room


class Calender(BaseModel):
    meetings: list[Meeting]
