from pydantic import BaseModel
from typing import Optional
from enum import Enum

class CellColor(Enum):
    BLACK = "Black"
    WHITE = "White"

class Player(BaseModel):
    name: str

class Cell(BaseModel):
    current_piece: Optional["ChessPiece"] = None
    color: CellColor



class ChessPiece(BaseModel):
    name: str

    @abstractmethod
    def possible_location_it_can_reach(self, board):


class Board(BaseModel):
    cells: list

class Game(BaseModel):
    