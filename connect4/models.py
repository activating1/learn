from pydantic import BaseModel
from enum import Enum
from typing import Optional


class CellColor(Enum):
    BLACK = "Black"
    WHITE = "White"


class Player(BaseModel):
    id: int
    color: CellColor

class WinStrategy:
    @abstractmethod
    def check_if_pattern_exists(self, cells, row, col, cell_color: CellColor):

class HorizontalPatternStrategy(WinStrategy):
    def check_if_pattern_exists(self, cells, row, col, cell_color: CellColor):
        horizontal_one_count = 0
        y = col-1

        while y >= 0:
            if cells[row][y]==cell_color:
                horizontal_one_count+=1
            else:
                break
            y = y-1

        y = col+1

        while y < len(cells):
            if cells[row][y]==cell_color:
                horizontal_one_count+=1
            else:
                break
            y = y+1

        return horizontal_one_count>=4


class VerticalPatternStrategy(WinStrategy):
    def check_if_pattern_exists(self, cells, row, col, cell_color):
        vertical_one_count = 0
        x = row - 1

        while x >= 0:
            if cells[x][col] == cell_color:
                vertical_one_count += 1
            else:
                break
            x = x - 1

        x = row + 1

        while x < len(cells[0]):
            if cells[x][col] == cell_color:
                vertical_one_count += 1
            else:
                break
            x = x + 1

        return vertical_one_count >= 4


class Board:
    BOARD_LEN = 7
    BOARD_WID = 6

    def __init__(self):
        self.win_strategies = [
            HorizontalPatternStrategy,
            VerticalPatternStrategy
        ]
        self.cells = [[0 for i in range(self.BOARD_WID)]] * self.BOARD_LEN

    def reset_board(self):
        self.cells = [[0 for i in range(self.BOARD_WID)]] * self.BOARD_LEN

    def check_if_cell_can_be_put_on_slot(self, slot_number):
        last_filled_cell = -1
        slot_list = self.cells[slot_number]
        for index, slot in enumerate(slot_list):
            if not slot:
                break
            last_filled_cell = index

        if last_filled_cell == self.BOARD_WID:
            return False
        return True

    def put_cell_on_slot(self, slot_number, player: Player):
        last_filled_cell = -1
        slot_list = self.cells[slot_number]
        for index, slot in enumerate(slot_list):
            if not slot:
                break
            last_filled_cell = index

        self.cells[slot_number][last_filled_cell+1] = player.color
        print(f"Cell was placed at {slot_number}, {last_filled_cell+1}")

    def check_if_4_cell_connects(self, x, y, player: Player):
        for strategy in self.win_strategies:
            if strategy.check_if_pattern_exists(self.cells, x, y, player.color)
                return True

        return False

class Game:
    def __init__(self):

Game:
 -board
 -players

 methods
 - start_game
 - add_player
 - is_won

Board:
 - reset_board
 - check_if_cell_can_be_put_on_slot(slot_number)
 - put_cell_on_slot(slot_number)
 - check_if_4_cell_connects(slot_number)

Player:
 - HumanPlayer
 - BotPlayer


MoveStrategy:


