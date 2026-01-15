"""
Chess Board - Manages the 8x8 grid and piece placement.
"""
from copy import deepcopy
from typing import List, Optional

from .enums import Color, PieceType
from .position import Position
from .piece import Piece, King, Queen, Rook, Bishop, Knight, Pawn


class Board:
    """
    Represents the chess board - an 8x8 grid.
    
    Board Layout:
    - Row 0 = White's back rank (rank 1)
    - Row 7 = Black's back rank (rank 8)
    - Col 0 = 'a' file, Col 7 = 'h' file
    """

    BOARD_SIZE = 8

    def __init__(self):
        # Initialize empty 8x8 grid
        self.grid: List[List[Optional[Piece]]] = [
            [None for _ in range(self.BOARD_SIZE)] for _ in range(self.BOARD_SIZE)
        ]
        self._setup_initial_position()

    def _setup_initial_position(self) -> None:
        """Set up all pieces in their starting positions."""
        # Setup White pieces (rows 0 and 1)
        self._setup_back_rank(0, Color.WHITE)
        self._setup_pawns(1, Color.WHITE)

        # Setup Black pieces (rows 7 and 6)
        self._setup_back_rank(7, Color.BLACK)
        self._setup_pawns(6, Color.BLACK)

    def _setup_back_rank(self, row: int, color: Color) -> None:
        """Set up the back rank (rooks, knights, bishops, queen, king)."""
        # Order: Rook, Knight, Bishop, Queen, King, Bishop, Knight, Rook
        piece_order = [Rook, Knight, Bishop, Queen, King, Bishop, Knight, Rook]
        
        for col, piece_class in enumerate(piece_order):
            position = Position(row, col)
            piece = piece_class(color, position)
            self.place_piece(piece, position)

    def _setup_pawns(self, row: int, color: Color) -> None:
        """Set up pawns on the given row."""
        for col in range(self.BOARD_SIZE):
            position = Position(row, col)
            pawn = Pawn(color, position)
            self.place_piece(pawn, position)

    def get_piece(self, position: Position) -> Optional[Piece]:
        """Get piece at given position, or None if empty."""
        if not position.is_valid():
            return None
        return self.grid[position.row][position.col]

    def place_piece(self, piece: Piece, position: Position) -> None:
        """Place a piece at the given position."""
        if not position.is_valid():
            raise ValueError(f"Invalid position: {position}")
        self.grid[position.row][position.col] = piece
        piece.position = position

    def remove_piece(self, position: Position) -> Optional[Piece]:
        """Remove and return piece at position, or None if empty."""
        if not position.is_valid():
            return None
        piece = self.grid[position.row][position.col]
        self.grid[position.row][position.col] = None
        return piece

    def move_piece(self, from_pos: Position, to_pos: Position) -> Optional[Piece]:
        """
        Move piece from one position to another.
        
        Returns:
            The captured piece if any, else None
        """
        piece = self.remove_piece(from_pos)
        if piece is None:
            raise ValueError(f"No piece at {from_pos}")

        captured = self.remove_piece(to_pos)  # Remove any piece at destination
        self.place_piece(piece, to_pos)
        piece.has_moved = True

        if captured:
            captured.is_captured = True

        return captured

    def get_king_position(self, color: Color) -> Optional[Position]:
        """Find the position of the king of given color."""
        for row in range(self.BOARD_SIZE):
            for col in range(self.BOARD_SIZE):
                piece = self.grid[row][col]
                if piece and piece.piece_type == PieceType.KING and piece.color == color:
                    return Position(row, col)
        return None

    def get_all_pieces(self, color: Optional[Color] = None) -> List[Piece]:
        """Get all pieces on the board, optionally filtered by color."""
        pieces = []
        for row in range(self.BOARD_SIZE):
            for col in range(self.BOARD_SIZE):
                piece = self.grid[row][col]
                if piece and (color is None or piece.color == color):
                    pieces.append(piece)
        return pieces

    def is_square_attacked(self, position: Position, by_color: Color) -> bool:
        """
        Check if a square is attacked by any piece of the given color.
        
        Args:
            position: The square to check
            by_color: The attacking color
            
        Returns:
            True if any piece of by_color can attack this square
        """
        for piece in self.get_all_pieces(by_color):
            potential_moves = piece.get_potential_moves(self)
            if position in potential_moves:
                return True
        return False

    def clone(self) -> "Board":
        """Create a deep copy of the board for move simulation."""
        new_board = Board.__new__(Board)
        new_board.grid = [[None for _ in range(self.BOARD_SIZE)] for _ in range(self.BOARD_SIZE)]
        
        for row in range(self.BOARD_SIZE):
            for col in range(self.BOARD_SIZE):
                piece = self.grid[row][col]
                if piece:
                    # Create a new piece of the same type
                    new_piece = piece.__class__(piece.color, Position(row, col))
                    new_piece.has_moved = piece.has_moved
                    new_piece.is_captured = piece.is_captured
                    new_board.grid[row][col] = new_piece
        
        return new_board

    def display(self) -> str:
        """Create a string representation of the board."""
        lines = []
        lines.append("  ╔═══╤═══╤═══╤═══╤═══╤═══╤═══╤═══╗")
        
        for row in range(self.BOARD_SIZE - 1, -1, -1):
            row_str = f"{row + 1} ║"
            for col in range(self.BOARD_SIZE):
                piece = self.grid[row][col]
                if piece:
                    symbol = piece.get_symbol()
                else:
                    # Checkered pattern
                    symbol = "·" if (row + col) % 2 == 0 else " "
                row_str += f" {symbol} │"
            # Remove last │ and add ║
            row_str = row_str[:-1] + "║"
            lines.append(row_str)
            
            if row > 0:
                lines.append("  ╟───┼───┼───┼───┼───┼───┼───┼───╢")
        
        lines.append("  ╚═══╧═══╧═══╧═══╧═══╧═══╧═══╧═══╝")
        lines.append("    a   b   c   d   e   f   g   h")
        
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.display()


