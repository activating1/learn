from pydantic import BaseModel
from typing import Optional


class User(BaseModel):
    id: int
    name: str


class Request(BaseModel):
    id: int
    payload: Optional[dict] = None
    params: Optional[dict] = None
