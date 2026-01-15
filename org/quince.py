"""Chess Game"""
import abc
from abc import abstractmethod


class Player(abc.ABC):
    def __init__(self, current_position):
        self.current_position = current_position

    def move(self, ):

    @abstractmethod
    def name(self):
        pass

    @abstractmethod
    def possible_moves(self):
        pass

class King(Player):

    def name(self):
        return "King"

    def possible_moves(self):
        """King moves one square in any direction"""
        return [
            (-1, -1), (-1, 0), (-1, 1),
            (0, -1),           (0, 1),
            (1, -1),  (1, 0),  (1, 1)
        ]


class Queen(Player):
    def name(self):
        return "Queen"

    def possible_moves(self):
        """Queen moves any number of squares along rank, file, or diagonal"""
        moves = []
        # Generate moves in all 8 directions up to board size (10x10)
        for i in range(1, 10):
            # Horizontal and vertical
            moves.extend([(i, 0), (-i, 0), (0, i), (0, -i)])
            # Diagonals
            moves.extend([(i, i), (-i, -i), (i, -i), (-i, i)])
        return moves


class Rook(Player):
    def name(self):
        return "Rook"

    def possible_moves(self):
        """Rook moves any number of squares along rank or file"""
        moves = []
        for i in range(1, 10):
            # Horizontal and vertical only
            moves.extend([(i, 0), (-i, 0), (0, i), (0, -i)])
        return moves


class Bishop(Player):
    def name(self):
        return "Bishop"

    def possible_moves(self):
        """Bishop moves any number of squares diagonally"""
        moves = []
        for i in range(1, 10):
            # Diagonals only
            moves.extend([(i, i), (-i, -i), (i, -i), (-i, i)])
        return moves


class Knight(Player):
    def name(self):
        return "Knight"

    def possible_moves(self):
        """Knight moves in an L-shape: 2 squares in one direction, 1 square perpendicular"""
        return [
            (-2, -1), (-2, 1), (-1, -2), (-1, 2),
            (1, -2),  (1, 2),  (2, -1),  (2, 1)
        ]


class WhitePawn(Player):
    def name(self):
        return "Pawn"

    def possible_moves(self):
        """Pawn moves forward one square (or two from starting position)"""
        # Note: This is simplified. Real pawns have different moves for:
        # - First move (can move 2 squares)
        # - Capturing (diagonal)
        # - Direction depends on color (white moves up, black moves down)
        return [
            (-1, 0),  # Forward one square (for white)
            (-2, 0),  # Forward two squares (first move only)
            # Diagonal captures would be: (-1, -1), (-1, 1)
        ]

class BlackPawn(Player):
    def name(self):
        return "Pawn"

    def possible_moves(self):
        """Pawn moves forward one square (or two from starting position)"""
        return [
            (1, 0),  # Forward one square (for black)
            (2, 0),  # Forward two squares (first move only)
        ]


class ChessGame:
    def __init__(self):
        self.game = [[0 for i in range(10)] for i in range(10)]

    def initialise_players(self):
        self.player1
