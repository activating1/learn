"""
Chess game enums - defines all enumeration types used across the chess game.
"""
from enum import Enum


class Color(Enum):
    """Represents the color of a player/piece."""
    WHITE = "white"
    BLACK = "black"

    def opposite(self) -> "Color":
        """Returns the opposite color."""
        return Color.BLACK if self == Color.WHITE else Color.WHITE


class PieceType(Enum):
    """Types of chess pieces."""
    KING = "K"
    QUEEN = "Q"
    ROOK = "R"
    BISHOP = "B"
    KNIGHT = "N"
    PAWN = "P"


class GameStatus(Enum):
    """Current status of the game."""
    ACTIVE = "active"
    CHECK = "check"
    CHECKMATE = "checkmate"
    STALEMATE = "stalemate"
    DRAW = "draw"
    RESIGNED = "resigned"


class MoveType(Enum):
    """Types of moves in chess."""
    NORMAL = "normal"
    CAPTURE = "capture"
    CASTLING_KINGSIDE = "castling_kingside"
    CASTLING_QUEENSIDE = "castling_queenside"
    EN_PASSANT = "en_passant"
    PROMOTION = "promotion"


