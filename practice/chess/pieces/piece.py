from ..models.model import *
from ..strategies.base import *


class Piece:
    def __init__(self, color: Color):
        self.color = color

    @abstractmethod
    def move_strategies(self):

    def is_valid_move(self, from_cell: Cell, to_cell: Cell, board: Board):
        for strategy in self.move_stategies:
            strategy: MoveStrategy
            if strategy.is_valid_move(from_cell, to_cell, board):
                return True

        return False


class Bishop(Piece):
    def move_strategies(self):
        return [HorizontalMoveStrategy(), VerticalMoveStrategy()]



class King(Piece):
    def move_strategies(self):
        return [KingMoveStrategy()]


class Queen(Piece):
    def move_strategies(self):
        return [HorizontalMoveStrategy(), VerticalMoveStrategy(), DiagonalMoveStrategy]


class Knight(Piece):
    def move_strategies(self):
        return [LMoveStrategy()]


class Rook(Piece):
    def move_strategies(self):
        return [DiagonalMoveStrategy()]


class Pawn(Piece):
    def move_strategies(self):
        return [CastlingMoveStrategy()]
