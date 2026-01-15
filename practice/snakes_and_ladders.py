# Snake and Ladders
import abc
from abc import abstractmethod
from logging import raiseExceptions

from pydantic import BaseModel
from enum import Enum

class ObstacleType(Enum):
    SNAKE = "Snake"
    LADDER = "Ladder"

class Obstacle(BaseModel, abc.ABC):
    id: int
    head: int
    tail: int

    @abstractmethod
    def get_obstacle_type(self):
        pass

class Ladder(Obstacle):
    def get_obstacle_type(self):
        return ObstacleType.LADDER

class Snake(Obstacle):
    def get_obstacle_type(self):
        return ObstacleType.SNAKE


class Cell(BaseModel):
    id: int
    obstacle: Obstacle

    def set_obstacle(self, obstacle):

    def is_obstacle_present(self):

    def get_final_location_details(self) -> (int, Obstacle):


class Board(BaseModel):
    cells: list
    

class Player(BaseModel):
    id: int
    curr_position: int


class DiceService:
    def roll_a_dice(self):

class SnakeService:
    def __init__(self):
        # all registered snakes

    def is_snake_present(self, index):

    def make_snake_bite_to_player(self, player):

class LadderService:
    def __init__(self):

    # all registered ladders

    def is_ladder_present(self, index):

    def make_ladder_bite_to_player(self, player):

class PlayerService:
    def register_player(self):

    def next_player_chance(self):

    def move_player(self, location):

    def complete_move:
        chance+=1

class Cell(BaseModel):
    id: int
    obstacle: Obstacle

class Board:
    cells
class Game:
    def __init__(self):

    def register_player(self, player):
    def register_snake(self, snake:Snake):

    def register_ladder(self, ladder: Ladder):

    def start_game(self):

        # make all player initial position as 0

    def move_player(self, move_count, player):
        # player service.next_player_chance !=player:
        #     raiseExceptions
        # roll a dice
        # compute new location
        # ladder service -> is ladder present
        # is snake present
        # check newly mapped location is obstacle present
        #player.move_player(location)
#         player.complete move
