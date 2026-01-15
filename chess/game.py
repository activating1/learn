"""
Game class - orchestrates the chess game.
Handles turn management, move validation, check/checkmate detection.
"""
from typing import List, Optional, Tuple

from .enums import Color, GameStatus, MoveType, PieceType
from .position import Position
from .piece import Piece, Pawn, create_piece
from .board import Board
from .player import Player
from .move import Move


class Game:
    """
    Main game orchestrator for Chess.
    
    Responsibilities:
    - Turn management
    - Move validation (including check prevention)
    - Check, checkmate, stalemate detection
    - Special moves: castling, en passant, pawn promotion
    - Move history
    """

    def __init__(self, white_player_name: str = "White", black_player_name: str = "Black"):
        self.board = Board()
        self.white_player = Player(white_player_name, Color.WHITE)
        self.black_player = Player(black_player_name, Color.BLACK)
        self.current_player = self.white_player  # White moves first
        self.status = GameStatus.ACTIVE
        self.move_history: List[Move] = []
        self.en_passant_target: Optional[Position] = None  # Square where en passant capture is possible

    @property
    def current_color(self) -> Color:
        """Get the color of the current player."""
        return self.current_player.color

    def get_opponent(self) -> Player:
        """Get the opponent player."""
        return self.black_player if self.current_player == self.white_player else self.white_player

    def switch_turn(self) -> None:
        """Switch to the other player's turn."""
        self.current_player = self.get_opponent()

    # ==================== CHECK DETECTION ====================

    def is_in_check(self, color: Color) -> bool:
        """Check if the king of given color is in check."""
        king_pos = self.board.get_king_position(color)
        if king_pos is None:
            return False
        return self.board.is_square_attacked(king_pos, color.opposite())

    def would_be_in_check(self, from_pos: Position, to_pos: Position) -> bool:
        """
        Check if making this move would leave the current player in check.
        Used to prevent illegal moves that expose the king.
        """
        # Simulate the move on a cloned board
        test_board = self.board.clone()
        piece = test_board.get_piece(from_pos)
        if piece is None:
            return True

        test_board.move_piece(from_pos, to_pos)
        
        # Check if king is in check after the move
        king_pos = test_board.get_king_position(piece.color)
        if king_pos is None:
            return True
        return test_board.is_square_attacked(king_pos, piece.color.opposite())

    # ==================== MOVE VALIDATION ====================

    def get_valid_moves(self, position: Position) -> List[Position]:
        """
        Get all valid moves for piece at given position.
        Filters out moves that would leave king in check.
        """
        piece = self.board.get_piece(position)
        if piece is None or piece.color != self.current_color:
            return []

        potential_moves = piece.get_potential_moves(self.board)
        valid_moves = []

        for to_pos in potential_moves:
            if not self.would_be_in_check(position, to_pos):
                valid_moves.append(to_pos)

        # Add special moves
        valid_moves.extend(self._get_castling_moves(piece))
        valid_moves.extend(self._get_en_passant_moves(piece))

        return valid_moves

    def is_valid_move(self, from_pos: Position, to_pos: Position) -> bool:
        """Check if a move is valid."""
        valid_moves = self.get_valid_moves(from_pos)
        return to_pos in valid_moves

    # ==================== SPECIAL MOVES ====================

    def _get_castling_moves(self, piece: Piece) -> List[Position]:
        """Get available castling moves for the king."""
        if piece.piece_type != PieceType.KING or piece.has_moved:
            return []

        moves = []
        row = 0 if piece.color == Color.WHITE else 7

        # Can't castle while in check
        if self.is_in_check(piece.color):
            return []

        # Kingside castling (O-O)
        if self._can_castle_kingside(piece.color, row):
            moves.append(Position(row, 6))  # g1 or g8

        # Queenside castling (O-O-O)
        if self._can_castle_queenside(piece.color, row):
            moves.append(Position(row, 2))  # c1 or c8

        return moves

    def _can_castle_kingside(self, color: Color, row: int) -> bool:
        """Check if kingside castling is possible."""
        # Check rook hasn't moved
        rook_pos = Position(row, 7)  # h1 or h8
        rook = self.board.get_piece(rook_pos)
        if rook is None or rook.piece_type != PieceType.ROOK or rook.has_moved:
            return False

        # Check squares between king and rook are empty
        for col in [5, 6]:  # f and g files
            if self.board.get_piece(Position(row, col)) is not None:
                return False

        # Check king doesn't pass through or end in check
        for col in [5, 6]:  # f and g files
            if self.board.is_square_attacked(Position(row, col), color.opposite()):
                return False

        return True

    def _can_castle_queenside(self, color: Color, row: int) -> bool:
        """Check if queenside castling is possible."""
        # Check rook hasn't moved
        rook_pos = Position(row, 0)  # a1 or a8
        rook = self.board.get_piece(rook_pos)
        if rook is None or rook.piece_type != PieceType.ROOK or rook.has_moved:
            return False

        # Check squares between king and rook are empty
        for col in [1, 2, 3]:  # b, c, d files
            if self.board.get_piece(Position(row, col)) is not None:
                return False

        # Check king doesn't pass through or end in check
        for col in [2, 3]:  # c and d files (king passes through d, ends on c)
            if self.board.is_square_attacked(Position(row, col), color.opposite()):
                return False

        return True

    def _get_en_passant_moves(self, piece: Piece) -> List[Position]:
        """Get en passant capture moves for a pawn."""
        if piece.piece_type != PieceType.PAWN or self.en_passant_target is None:
            return []

        moves = []
        direction = 1 if piece.color == Color.WHITE else -1

        # Check if pawn can capture en passant
        for col_delta in [-1, 1]:
            capture_pos = Position(piece.position.row + direction, piece.position.col + col_delta)
            if capture_pos == self.en_passant_target:
                # Verify it doesn't leave king in check
                if not self.would_be_in_check(piece.position, capture_pos):
                    moves.append(capture_pos)

        return moves

    # ==================== MAKE MOVE ====================

    def make_move(self, from_pos: Position, to_pos: Position, 
                  promotion_type: Optional[PieceType] = None) -> Tuple[bool, str]:
        """
        Make a move on the board.
        
        Args:
            from_pos: Starting position
            to_pos: Ending position
            promotion_type: For pawn promotion, the piece type to promote to
            
        Returns:
            Tuple of (success: bool, message: str)
        """
        # Check game is still active
        if self.status in [GameStatus.CHECKMATE, GameStatus.STALEMATE, GameStatus.RESIGNED]:
            return False, "Game is over"

        # Get piece
        piece = self.board.get_piece(from_pos)
        if piece is None:
            return False, "No piece at that position"

        if piece.color != self.current_color:
            return False, f"It's {self.current_color.value}'s turn"

        # Validate move
        if not self.is_valid_move(from_pos, to_pos):
            return False, "Invalid move"

        # Determine move type and execute
        move_type = self._determine_move_type(piece, from_pos, to_pos)
        captured_piece = None

        # Handle special moves
        if move_type == MoveType.CASTLING_KINGSIDE:
            self._execute_castling(piece.color, kingside=True)
        elif move_type == MoveType.CASTLING_QUEENSIDE:
            self._execute_castling(piece.color, kingside=False)
        elif move_type == MoveType.EN_PASSANT:
            captured_piece = self._execute_en_passant(from_pos, to_pos)
        else:
            # Normal move or capture
            captured_piece = self.board.move_piece(from_pos, to_pos)

        # Handle pawn promotion
        if move_type == MoveType.PROMOTION or self._is_promotion(piece, to_pos):
            move_type = MoveType.PROMOTION
            if promotion_type is None:
                promotion_type = PieceType.QUEEN  # Default to queen
            self._execute_promotion(to_pos, piece.color, promotion_type)

        # Record captured piece
        if captured_piece:
            self.current_player.add_captured_piece(captured_piece)
            if move_type == MoveType.NORMAL:
                move_type = MoveType.CAPTURE

        # Create and record move
        move = Move(
            from_pos=from_pos,
            to_pos=to_pos,
            piece=piece,
            captured_piece=captured_piece,
            move_type=move_type,
            promotion_piece_type=promotion_type if move_type == MoveType.PROMOTION else None
        )
        self.move_history.append(move)

        # Update en passant target
        self._update_en_passant_target(piece, from_pos, to_pos)

        # Switch turn
        self.switch_turn()

        # Update game status
        self._update_game_status()

        return True, f"Move: {move}"

    def _determine_move_type(self, piece: Piece, from_pos: Position, to_pos: Position) -> MoveType:
        """Determine the type of move being made."""
        # Castling
        if piece.piece_type == PieceType.KING and abs(from_pos.col - to_pos.col) == 2:
            if to_pos.col > from_pos.col:
                return MoveType.CASTLING_KINGSIDE
            else:
                return MoveType.CASTLING_QUEENSIDE

        # En passant
        if piece.piece_type == PieceType.PAWN and to_pos == self.en_passant_target:
            return MoveType.EN_PASSANT

        # Promotion
        if self._is_promotion(piece, to_pos):
            return MoveType.PROMOTION

        # Capture
        if self.board.get_piece(to_pos) is not None:
            return MoveType.CAPTURE

        return MoveType.NORMAL

    def _is_promotion(self, piece: Piece, to_pos: Position) -> bool:
        """Check if this is a pawn promotion move."""
        if piece.piece_type != PieceType.PAWN:
            return False
        promotion_row = 7 if piece.color == Color.WHITE else 0
        return to_pos.row == promotion_row

    def _execute_castling(self, color: Color, kingside: bool) -> None:
        """Execute a castling move."""
        row = 0 if color == Color.WHITE else 7
        
        if kingside:
            # King: e -> g, Rook: h -> f
            self.board.move_piece(Position(row, 4), Position(row, 6))
            self.board.move_piece(Position(row, 7), Position(row, 5))
        else:
            # King: e -> c, Rook: a -> d
            self.board.move_piece(Position(row, 4), Position(row, 2))
            self.board.move_piece(Position(row, 0), Position(row, 3))

    def _execute_en_passant(self, from_pos: Position, to_pos: Position) -> Piece:
        """Execute an en passant capture."""
        # Move pawn
        self.board.move_piece(from_pos, to_pos)
        
        # Remove captured pawn (it's behind the en passant target)
        captured_pos = Position(from_pos.row, to_pos.col)
        captured = self.board.remove_piece(captured_pos)
        if captured:
            captured.is_captured = True
        return captured

    def _execute_promotion(self, position: Position, color: Color, piece_type: PieceType) -> None:
        """Promote a pawn to another piece."""
        self.board.remove_piece(position)
        new_piece = create_piece(piece_type, color, position)
        new_piece.has_moved = True
        self.board.place_piece(new_piece, position)

    def _update_en_passant_target(self, piece: Piece, from_pos: Position, to_pos: Position) -> None:
        """Update the en passant target square after a move."""
        # En passant is only possible immediately after a pawn moves two squares
        if piece.piece_type == PieceType.PAWN and abs(from_pos.row - to_pos.row) == 2:
            # The en passant target is the square the pawn "skipped"
            middle_row = (from_pos.row + to_pos.row) // 2
            self.en_passant_target = Position(middle_row, to_pos.col)
        else:
            self.en_passant_target = None

    # ==================== GAME STATUS ====================

    def _update_game_status(self) -> None:
        """Update game status after a move."""
        if self.is_in_check(self.current_color):
            if self._has_no_legal_moves():
                self.status = GameStatus.CHECKMATE
            else:
                self.status = GameStatus.CHECK
        elif self._has_no_legal_moves():
            self.status = GameStatus.STALEMATE
        else:
            self.status = GameStatus.ACTIVE

    def _has_no_legal_moves(self) -> bool:
        """Check if current player has no legal moves."""
        for piece in self.board.get_all_pieces(self.current_color):
            if self.get_valid_moves(piece.position):
                return False
        return True

    def resign(self) -> None:
        """Current player resigns."""
        self.current_player.resign()
        self.status = GameStatus.RESIGNED

    def is_game_over(self) -> bool:
        """Check if the game is over."""
        return self.status in [GameStatus.CHECKMATE, GameStatus.STALEMATE, 
                               GameStatus.DRAW, GameStatus.RESIGNED]

    def get_winner(self) -> Optional[Player]:
        """Get the winner of the game, if any."""
        if self.status == GameStatus.CHECKMATE:
            return self.get_opponent()  # The player who just moved won
        if self.status == GameStatus.RESIGNED:
            return self.get_opponent()
        return None

    # ==================== DISPLAY ====================

    def display(self) -> str:
        """Create a string representation of the game state."""
        lines = []
        lines.append(f"\n{'='*50}")
        lines.append(f"  {self.white_player.name} (White) vs {self.black_player.name} (Black)")
        lines.append(f"{'='*50}")
        lines.append("")
        lines.append(self.board.display())
        lines.append("")
        lines.append(f"Turn: {self.current_player.name} ({self.current_color.value})")
        lines.append(f"Status: {self.status.value.upper()}")
        
        if self.move_history:
            last_move = self.move_history[-1]
            lines.append(f"Last move: {last_move}")
        
        # Show captured pieces
        white_captured = self.white_player.captured_pieces
        black_captured = self.black_player.captured_pieces
        
        if white_captured:
            captured_str = " ".join(p.get_symbol() for p in white_captured)
            lines.append(f"White captured: {captured_str}")
        if black_captured:
            captured_str = " ".join(p.get_symbol() for p in black_captured)
            lines.append(f"Black captured: {captured_str}")
        
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.display()


