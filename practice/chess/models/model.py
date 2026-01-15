from pydantic import BaseModel
from typing import Optional
from enum import Enum


class Color(Enum):
    WHITE = "White"
    BLACK = "Black"

class ChessPiece(BaseModel):
    color: Color
    name: str

class Cell(BaseModel):
    color: Color
    current_piece: