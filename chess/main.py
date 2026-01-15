"""
Chess CLI - Command line interface to play chess.
"""
import sys
from typing import Optional

from .enums import Color, GameStatus, PieceType
from .position import Position
from .game import Game


class ChessCLI:
    """
    Command-line interface for playing chess.
    """

    def __init__(self):
        self.game: Optional[Game] = None

    def start(self) -> None:
        """Start a new chess game."""
        print("\n" + "="*60)
        print("          ♚ CHESS - Command Line Interface ♔")
        print("="*60)
        
        white_name = input("\nEnter White player's name (or press Enter for 'White'): ").strip()
        black_name = input("Enter Black player's name (or press Enter for 'Black'): ").strip()
        
        self.game = Game(
            white_player_name=white_name or "White",
            black_player_name=black_name or "Black"
        )
        
        print(self.game.display())
        self._show_help()
        self._game_loop()

    def _show_help(self) -> None:
        """Display help information."""
        print("\n📖 Commands:")
        print("  - Move: Enter move in format 'e2 e4' or 'e2e4'")
        print("  - Show valid moves: Type a square like 'e2' to see valid moves")
        print("  - Resign: Type 'resign' to give up")
        print("  - Help: Type 'help' for this message")
        print("  - Quit: Type 'quit' or 'exit' to quit")
        print()

    def _game_loop(self) -> None:
        """Main game loop."""
        while not self.game.is_game_over():
            try:
                user_input = input(f"\n{self.game.current_player.name}'s move: ").strip().lower()
                
                if not user_input:
                    continue
                
                if user_input in ['quit', 'exit', 'q']:
                    print("\nThanks for playing! Goodbye.")
                    sys.exit(0)
                
                if user_input == 'help':
                    self._show_help()
                    continue
                
                if user_input == 'resign':
                    self.game.resign()
                    print(f"\n{self.game.get_opponent().name} wins by resignation!")
                    break
                
                if user_input == 'board':
                    print(self.game.display())
                    continue
                
                # Check if it's a single square (show valid moves)
                if len(user_input) == 2 and user_input[0].isalpha() and user_input[1].isdigit():
                    self._show_valid_moves(user_input)
                    continue
                
                # Parse move
                from_pos, to_pos = self._parse_move(user_input)
                if from_pos is None or to_pos is None:
                    print("❌ Invalid format. Use 'e2 e4' or 'e2e4'")
                    continue
                
                # Check for pawn promotion
                promotion_type = None
                piece = self.game.board.get_piece(from_pos)
                if piece and piece.piece_type == PieceType.PAWN:
                    promotion_row = 7 if piece.color == Color.WHITE else 0
                    if to_pos.row == promotion_row:
                        promotion_type = self._ask_promotion()
                
                # Make the move
                success, message = self.game.make_move(from_pos, to_pos, promotion_type)
                
                if success:
                    print(f"\n✅ {message}")
                    print(self.game.display())
                    
                    # Check for game-ending conditions
                    if self.game.status == GameStatus.CHECK:
                        print(f"\n⚠️  CHECK! {self.game.current_player.name} is in check.")
                    elif self.game.status == GameStatus.CHECKMATE:
                        winner = self.game.get_winner()
                        print(f"\n🏆 CHECKMATE! {winner.name} wins!")
                    elif self.game.status == GameStatus.STALEMATE:
                        print("\n🤝 STALEMATE! The game is a draw.")
                else:
                    print(f"❌ {message}")
            
            except KeyboardInterrupt:
                print("\n\nGame interrupted. Goodbye!")
                sys.exit(0)
            except Exception as e:
                print(f"❌ Error: {e}")

        self._show_game_over()

    def _parse_move(self, move_str: str) -> tuple:
        """
        Parse move string into from and to positions.
        
        Accepts formats:
        - 'e2 e4' (space separated)
        - 'e2e4' (continuous)
        """
        move_str = move_str.replace(' ', '').lower()
        
        if len(move_str) != 4:
            return None, None
        
        try:
            from_pos = Position.from_chess_notation(move_str[:2])
            to_pos = Position.from_chess_notation(move_str[2:])
            return from_pos, to_pos
        except ValueError:
            return None, None

    def _show_valid_moves(self, square: str) -> None:
        """Show valid moves for a piece at the given square."""
        try:
            pos = Position.from_chess_notation(square)
            piece = self.game.board.get_piece(pos)
            
            if piece is None:
                print(f"No piece at {square}")
                return
            
            if piece.color != self.game.current_color:
                print(f"That's not your piece! It's {self.game.current_color.value}'s turn.")
                return
            
            valid_moves = self.game.get_valid_moves(pos)
            
            if valid_moves:
                moves_str = ", ".join(m.to_chess_notation() for m in valid_moves)
                print(f"✅ {piece.piece_type.name} at {square} can move to: {moves_str}")
            else:
                print(f"❌ {piece.piece_type.name} at {square} has no valid moves")
        
        except ValueError as e:
            print(f"Invalid square: {e}")

    def _ask_promotion(self) -> PieceType:
        """Ask user which piece to promote pawn to."""
        print("\n🎉 Pawn promotion! Choose a piece:")
        print("  Q - Queen")
        print("  R - Rook")
        print("  B - Bishop")
        print("  N - Knight")
        
        while True:
            choice = input("Promote to (Q/R/B/N): ").strip().upper()
            promotion_map = {
                'Q': PieceType.QUEEN,
                'R': PieceType.ROOK,
                'B': PieceType.BISHOP,
                'N': PieceType.KNIGHT
            }
            if choice in promotion_map:
                return promotion_map[choice]
            print("Invalid choice. Please enter Q, R, B, or N.")

    def _show_game_over(self) -> None:
        """Display game over message."""
        print("\n" + "="*50)
        print("              GAME OVER")
        print("="*50)
        
        if self.game.status == GameStatus.CHECKMATE:
            winner = self.game.get_winner()
            print(f"\n🏆 CHECKMATE! {winner.name} wins!")
        elif self.game.status == GameStatus.STALEMATE:
            print("\n🤝 STALEMATE! The game is a draw.")
        elif self.game.status == GameStatus.RESIGNED:
            winner = self.game.get_winner()
            print(f"\n🏆 {winner.name} wins by resignation!")
        
        # Show final material count
        white_value = self.game.white_player.get_captured_value()
        black_value = self.game.black_player.get_captured_value()
        print(f"\nMaterial captured:")
        print(f"  White captured {white_value} points worth of material")
        print(f"  Black captured {black_value} points worth of material")
        
        print("\nThanks for playing! ♟️")


def main():
    """Entry point for the chess CLI."""
    cli = ChessCLI()
    cli.start()


if __name__ == "__main__":
    main()


