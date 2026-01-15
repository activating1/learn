from ..pieces.piece import *


class InvalidMoveException(Exception):
    pass


class Cell:
    def __init__(self, location: tuple, piece=None):
        self.location = location
        self.piece: Piece = piece

    def is_valid_move(self, to_cell: Cell, board):
        if not self.piece:
            raise InvalidMoveException("No piece to move")

        if not self.piece.is_valid_move(from_cell=self, to_cell=to_cell, board=board):
            raise InvalidMoveException("Invalid move")

        return True

