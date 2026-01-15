import abc
from abc import abstractmethod


class MoveStrategy(abc.ABC):
    @abstractmethod
    def is_valid_move(self, from_cell, to_cell, board):
        pass


class LMoveStrategy(MoveStrategy):
    def is_valid_move(self, from_cell, to_cell, board):
        des_i = to_cell.location[0]
        des_j = to_cell.location[1]

        str_i = to_cell.location[0]
        str_j = to_cell.location[1]

        if des_i >= 8 or des_i < 0 or des_j >= 8 or des_j < 0:
            return False

        diff_i = abs(des_i - str_i)
        diff_j = abs(des_j - str_j)

        if (diff_i, diff_j) not in [(2, 1), (1, 2)]:
            return False

        # check if opposite same color piece does not exist.
        if to_cell.piece and from_cell.piece.color == to_cell.piece.color:
            return False
        return True


class HorizontalMoveStrategy(MoveStrategy):
    def is_valid_move(self, from_cell, to_cell, board):
        des_i = to_cell.location[0]
        des_j = to_cell.location[1]

        str_i = to_cell.location[0]
        str_j = to_cell.location[1]

        if des_i >= 8 or des_i < 0 or des_j >= 8 or des_j < 0:
            return False

        if des_j != des_i and str_i != str_j:
            return False

        # check if opposite same color piece does not exist.
        if to_cell.piece and from_cell.piece.color == to_cell.piece.color:
            return False


        return True

class VerticalMoveStrategy(MoveStrategy):
    def is_valid_move(self, from_cell, to_cell, board):
        des_i = to_cell.location[0]
        des_j = to_cell.location[1]

        str_i = to_cell.location[0]
        str_j = to_cell.location[1]

        if des_i >= 8 or des_i < 0 or des_j >= 8 or des_j < 0:
            return False

        if des_j != des_i and str_i != str_j:
            return False

        # check if opposite same color piece does not exist.
        if to_cell.piece and from_cell.piece.color == to_cell.piece.color:
            return False


        return True


class DiagonalMoveStrategy(MoveStrategy):
    def is_valid_move(self, from_cell, to_cell, board):
        des_i = to_cell.location[0]
        des_j = to_cell.location[1]

        str_i = to_cell.location[0]
        str_j = to_cell.location[1]

        # check if both are not same
        if str_i == des_i and str_j == des_j:
            return False

        # if des going outside
        if des_i >= 8 or des_i < 0 or des_j >= 8 or des_j < 0:
            return False

        # if slope not equal
        if des_j-str_j != des_i-str_i:
            return False

        # check if opposite same color piece does not exist.
        if to_cell.piece and from_cell.piece.color == to_cell.piece.color:
            return False

        # code to iterate diagonally.
        return True


class KingMoveStrategy(MoveStrategy):
    def is_valid_move(self, from_cell, to_cell, board):
        # implement
        return True


class CastlingMoveStrategy(MoveStrategy):
    def is_valid_move(self, from_cell, to_cell, board):
        # implement
        return True
