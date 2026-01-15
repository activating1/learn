"""
Chess Game - A complete chess implementation in Python.

Usage:
    from chess import Game
    
    game = Game("Alice", "Bob")
    game.make_move(Position.from_chess_notation("e2"), Position.from_chess_notation("e4"))
    print(game.display())

Or run the CLI:
    python -m chess.main
"""

from .enums import Color, PieceType, GameStatus, MoveType
from .position import Position
from .piece import Piece, King, Queen, Rook, Bishop, Knight, Pawn, create_piece
from .board import Board
from .player import Player
from .move import Move
from .game import Game

__all__ = [
    # Enums
    "Color",
    "PieceType", 
    "GameStatus",
    "MoveType",
    # Core classes
    "Position",
    "Piece",
    "King",
    "Queen",
    "Rook",
    "Bishop", 
    "Knight",
    "Pawn",
    "create_piece",
    "Board",
    "Player",
    "Move",
    "Game",
]


