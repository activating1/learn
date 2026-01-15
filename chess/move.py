"""
Move class - represents a chess move.
"""
from dataclasses import dataclass
from typing import Optional

from .enums import MoveType, PieceType
from .position import Position
from .piece import Piece


@dataclass
class Move:
    """
    Represents a chess move.
    
    Attributes:
        from_pos: Starting position
        to_pos: Ending position
        piece: The piece being moved
        captured_piece: The piece captured (if any)
        move_type: Type of move (normal, capture, castling, etc.)
        promotion_piece_type: For pawn promotion, the piece type to promote to
    """
    from_pos: Position
    to_pos: Position
    piece: Piece
    captured_piece: Optional[Piece] = None
    move_type: MoveType = MoveType.NORMAL
    promotion_piece_type: Optional[PieceType] = None

    def to_algebraic_notation(self) -> str:
        """
        Convert move to standard algebraic notation.
        
        Examples:
        - e4 (pawn to e4)
        - Nf3 (knight to f3)
        - Bxc6 (bishop captures on c6)
        - O-O (kingside castling)
        - O-O-O (queenside castling)
        - e8=Q (pawn promotion to queen)
        """
        # Castling
        if self.move_type == MoveType.CASTLING_KINGSIDE:
            return "O-O"
        if self.move_type == MoveType.CASTLING_QUEENSIDE:
            return "O-O-O"

        notation = ""

        # Piece symbol (not for pawns)
        if self.piece.piece_type != PieceType.PAWN:
            notation += self.piece.piece_type.value

        # Capture indicator
        if self.captured_piece or self.move_type == MoveType.CAPTURE:
            if self.piece.piece_type == PieceType.PAWN:
                # For pawn captures, include the file
                notation += self.from_pos.to_chess_notation()[0]
            notation += "x"

        # Destination square
        notation += self.to_pos.to_chess_notation()

        # Promotion
        if self.move_type == MoveType.PROMOTION and self.promotion_piece_type:
            notation += f"={self.promotion_piece_type.value}"

        return notation

    def __str__(self) -> str:
        return self.to_algebraic_notation()

    def __repr__(self) -> str:
        return f"Move({self.from_pos} -> {self.to_pos}, {self.piece.piece_type.name})"


