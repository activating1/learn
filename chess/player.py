"""Player class - represents a chess player."""
from __future__ import annotations

from .enums import Color
from .piece import Piece


class Player:
    """Represents a chess player.

    Attributes:
        name: Player's name
        color: WHITE or BLACK
        captured_pieces: List of pieces this player has captured
    """

    def __init__(self, name: str, color: Color) -> None:
        self.name = name
        self.color = color
        self.captured_pieces: list[Piece] = []
        self.has_resigned = False

    def add_captured_piece(self, piece: Piece) -> None:
        """Add a captured piece to this player's collection."""
        self.captured_pieces.append(piece)

    def get_captured_value(self) -> int:
        """Calculate total value of captured pieces.

        Standard piece values: Pawn=1, Knight=3, Bishop=3, Rook=5, Queen=9
        """
        from .enums import PieceType

        values = {
            PieceType.PAWN: 1,
            PieceType.KNIGHT: 3,
            PieceType.BISHOP: 3,
            PieceType.ROOK: 5,
            PieceType.QUEEN: 9,
            PieceType.KING: 0,  # King can't be captured
        }
        return sum(values[piece.piece_type] for piece in self.captured_pieces)

    def resign(self) -> None:
        """Player resigns from the game."""
        self.has_resigned = True

    def __str__(self) -> str:
        """Return string representation."""
        return f"{self.name} ({self.color.value})"

    def __repr__(self) -> str:
        """Return repr string."""
        return f"Player(name={self.name}, color={self.color})"
