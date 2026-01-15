"""
Position value object - represents a cell on the chess board.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    """
    Represents a position on the chess board.
    
    Row 0 = White's back rank (rank 1 in chess notation)
    Row 7 = Black's back rank (rank 8 in chess notation)
    Col 0 = 'a' file, Col 7 = 'h' file
    """
    row: int
    col: int

    def is_valid(self) -> bool:
        """Check if position is within board bounds (0-7)."""
        return 0 <= self.row <= 7 and 0 <= self.col <= 7

    def to_chess_notation(self) -> str:
        """Convert to standard chess notation (e.g., 'e4')."""
        if not self.is_valid():
            return "invalid"
        col_letter = chr(ord('a') + self.col)
        row_number = self.row + 1
        return f"{col_letter}{row_number}"

    @classmethod
    def from_chess_notation(cls, notation: str) -> "Position":
        """
        Create position from chess notation (e.g., 'e4').
        
        Args:
            notation: String like 'e4', 'a1', 'h8'
            
        Returns:
            Position object
            
        Raises:
            ValueError: If notation is invalid
        """
        if len(notation) != 2:
            raise ValueError(f"Invalid notation: {notation}")
        
        col_letter = notation[0].lower()
        row_number = notation[1]
        
        if col_letter < 'a' or col_letter > 'h':
            raise ValueError(f"Invalid column: {col_letter}")
        
        if not row_number.isdigit() or int(row_number) < 1 or int(row_number) > 8:
            raise ValueError(f"Invalid row: {row_number}")
        
        col = ord(col_letter) - ord('a')
        row = int(row_number) - 1
        
        return cls(row=row, col=col)

    def __str__(self) -> str:
        return self.to_chess_notation()

    def __repr__(self) -> str:
        return f"Position({self.row}, {self.col}) -> {self.to_chess_notation()}"


