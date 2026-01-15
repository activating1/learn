"""
Chess pieces - Abstract base class and all 6 piece implementations.
Each piece knows its movement rules.
"""
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List

from .enums import Color, PieceType
from .position import Position

if TYPE_CHECKING:
    from .board import Board


class Piece(ABC):
    """
    Abstract base class for all chess pieces.
    Each piece knows how to calculate its valid moves.
    """

    def __init__(self, color: Color, position: Position, piece_type: PieceType):
        self.color = color
        self.position = position
        self.piece_type = piece_type
        self.is_captured = False
        self.has_moved = False

    @abstractmethod
    def get_potential_moves(self, board: "Board") -> List[Position]:
        """
        Get all potential moves for this piece (ignoring check).
        
        Args:
            board: The current board state
            
        Returns:
            List of positions this piece can potentially move to
        """
        pass

    def get_symbol(self) -> str:
        """Get display symbol for the piece."""
        symbol = self.piece_type.value
        return symbol if self.color == Color.WHITE else symbol.lower()

    def _get_moves_in_direction(
        self, board: "Board", row_delta: int, col_delta: int, max_steps: int = 7
    ) -> List[Position]:
        """
        Helper to get moves in a straight line direction.
        Used by Rook, Bishop, and Queen.
        
        Args:
            board: Current board state
            row_delta: Direction change in row (-1, 0, or 1)
            col_delta: Direction change in column (-1, 0, or 1)
            max_steps: Maximum number of steps (7 for sliding pieces, 1 for king)
        """
        moves = []
        current_row = self.position.row + row_delta
        current_col = self.position.col + col_delta
        steps = 0

        while steps < max_steps:
            pos = Position(current_row, current_col)
            if not pos.is_valid():
                break

            piece_at_pos = board.get_piece(pos)
            if piece_at_pos is None:
                # Empty square - can move here
                moves.append(pos)
            elif piece_at_pos.color != self.color:
                # Enemy piece - can capture, but can't go further
                moves.append(pos)
                break
            else:
                # Own piece - blocked
                break

            current_row += row_delta
            current_col += col_delta
            steps += 1

        return moves

    def __str__(self) -> str:
        return f"{self.color.value} {self.piece_type.name} at {self.position}"

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}({self.color}, {self.position})"


class King(Piece):
    """
    The King - moves one square in any direction.
    Special move: Castling (handled in Game class).
    """

    def __init__(self, color: Color, position: Position):
        super().__init__(color, position, PieceType.KING)

    def get_potential_moves(self, board: "Board") -> List[Position]:
        moves = []
        # King moves one square in all 8 directions
        directions = [
            (-1, -1), (-1, 0), (-1, 1),
            (0, -1),          (0, 1),
            (1, -1),  (1, 0), (1, 1)
        ]

        for row_delta, col_delta in directions:
            moves.extend(self._get_moves_in_direction(board, row_delta, col_delta, max_steps=1))

        return moves

    def get_symbol(self) -> str:
        return "♔" if self.color == Color.WHITE else "♚"


class Queen(Piece):
    """
    The Queen - moves any number of squares in any direction (combines Rook + Bishop).
    """

    def __init__(self, color: Color, position: Position):
        super().__init__(color, position, PieceType.QUEEN)

    def get_potential_moves(self, board: "Board") -> List[Position]:
        moves = []
        # Queen combines rook and bishop movements
        directions = [
            (-1, 0), (1, 0), (0, -1), (0, 1),  # Rook directions
            (-1, -1), (-1, 1), (1, -1), (1, 1)  # Bishop directions
        ]

        for row_delta, col_delta in directions:
            moves.extend(self._get_moves_in_direction(board, row_delta, col_delta))

        return moves

    def get_symbol(self) -> str:
        return "♕" if self.color == Color.WHITE else "♛"


class Rook(Piece):
    """
    The Rook - moves any number of squares horizontally or vertically.
    """

    def __init__(self, color: Color, position: Position):
        super().__init__(color, position, PieceType.ROOK)

    def get_potential_moves(self, board: "Board") -> List[Position]:
        moves = []
        # Rook moves in 4 directions: up, down, left, right
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]

        for row_delta, col_delta in directions:
            moves.extend(self._get_moves_in_direction(board, row_delta, col_delta))

        return moves

    def get_symbol(self) -> str:
        return "♖" if self.color == Color.WHITE else "♜"


class Bishop(Piece):
    """
    The Bishop - moves any number of squares diagonally.
    """

    def __init__(self, color: Color, position: Position):
        super().__init__(color, position, PieceType.BISHOP)

    def get_potential_moves(self, board: "Board") -> List[Position]:
        moves = []
        # Bishop moves in 4 diagonal directions
        directions = [(-1, -1), (-1, 1), (1, -1), (1, 1)]

        for row_delta, col_delta in directions:
            moves.extend(self._get_moves_in_direction(board, row_delta, col_delta))

        return moves

    def get_symbol(self) -> str:
        return "♗" if self.color == Color.WHITE else "♝"


class Knight(Piece):
    """
    The Knight - moves in an 'L' shape: 2 squares in one direction and 1 square perpendicular.
    Can jump over other pieces.
    """

    def __init__(self, color: Color, position: Position):
        super().__init__(color, position, PieceType.KNIGHT)

    def get_potential_moves(self, board: "Board") -> List[Position]:
        moves = []
        # Knight's L-shaped moves
        knight_moves = [
            (-2, -1), (-2, 1), (-1, -2), (-1, 2),
            (1, -2), (1, 2), (2, -1), (2, 1)
        ]

        for row_delta, col_delta in knight_moves:
            new_pos = Position(self.position.row + row_delta, self.position.col + col_delta)
            if new_pos.is_valid():
                piece_at_pos = board.get_piece(new_pos)
                if piece_at_pos is None or piece_at_pos.color != self.color:
                    moves.append(new_pos)

        return moves

    def get_symbol(self) -> str:
        return "♘" if self.color == Color.WHITE else "♞"


class Pawn(Piece):
    """
    The Pawn - moves forward one square (or two from starting position).
    Captures diagonally. Special moves: en passant, promotion.
    """

    def __init__(self, color: Color, position: Position):
        super().__init__(color, position, PieceType.PAWN)

    def get_potential_moves(self, board: "Board") -> List[Position]:
        moves = []
        # Direction depends on color (White moves up, Black moves down)
        direction = 1 if self.color == Color.WHITE else -1
        start_row = 1 if self.color == Color.WHITE else 6

        # Forward move (one square)
        one_forward = Position(self.position.row + direction, self.position.col)
        if one_forward.is_valid() and board.get_piece(one_forward) is None:
            moves.append(one_forward)

            # Two squares forward from starting position
            if self.position.row == start_row:
                two_forward = Position(self.position.row + 2 * direction, self.position.col)
                if two_forward.is_valid() and board.get_piece(two_forward) is None:
                    moves.append(two_forward)

        # Diagonal captures
        for col_delta in [-1, 1]:
            capture_pos = Position(self.position.row + direction, self.position.col + col_delta)
            if capture_pos.is_valid():
                piece_at_pos = board.get_piece(capture_pos)
                if piece_at_pos is not None and piece_at_pos.color != self.color:
                    moves.append(capture_pos)

        # En passant handling is done in the Game class

        return moves

    def get_symbol(self) -> str:
        return "♙" if self.color == Color.WHITE else "♟"


# Factory function to create pieces
def create_piece(piece_type: PieceType, color: Color, position: Position) -> Piece:
    """Factory function to create a piece of the given type."""
    piece_classes = {
        PieceType.KING: King,
        PieceType.QUEEN: Queen,
        PieceType.ROOK: Rook,
        PieceType.BISHOP: Bishop,
        PieceType.KNIGHT: Knight,
        PieceType.PAWN: Pawn,
    }
    return piece_classes[piece_type](color, position)


