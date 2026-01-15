
"""
Interface SnakeGame {
moveSnake(snakeDirection);
isGameOver();
}
"""
from collections import deque
from enum import Enum

class GameOverException(Exception):
    pass

class Dir(Enum):
    UP = "Up"
    DOWN = "Down"
    RIGHT = "Right"
    LEFT = "Left"

class GameStrategy(Enum):
    EAT_FOOD = "Eat Food"
    MOVE_5_POINTS = "Move 5 Points"


class Snake:

    def __init__(self, game_strategy=GameStrategy.EAT_FOOD):
        self.matrix = [[0 for i in range(100)] for i in range(100)]

        self.snake_pointers = deque()
        self.strategy = game_strategy
        self.snake_pointers.append((50,50))
        self.snake_pointers.append((50,51))
        self.snake_pointers.append((50,52))
        self.count = 0

    def add_food(self, x, y):
        print("Adding food at", x, y)
        self.matrix[x][y] = 1

    def get_new_pointer(self, dir):
        point = self.snake_pointers[-1]
        if dir == Dir.UP:
            return (point[0]+1, point[1])
        elif dir == Dir.DOWN:
            return (point[0]-1, point[1])
        elif dir == Dir.LEFT:
            return (point[0], point[1]-1,)
        elif dir == Dir.RIGHT:
            return (point[0], point[1]+1,)

    def check_if_game_over(self, new_point):
        if new_point in self.snake_pointers:
            raise GameOverException("Game Over")

        if new_point[0]>=100 or new_point[0]<0 or new_point[1]>=100 or new_point[1]<0:
            raise GameOverException("Game Over")

    def append_point(self, dir):
        new_point = self.get_new_pointer(dir=dir)

        if not self.check_if_game_over(new_point):
            self.snake_pointers.append(new_point)

        return new_point

    def check_if_snake_size_will_be_increased(self):
        if self.strategy == GameStrategy.EAT_FOOD:
            if food_present := self.matrix[self.snake_pointers[-1][0]][self.snake_pointers[-1][1]]:
                print("Food present at ", self.snake_pointers[-1], "Eating it and increasing size")
                self.matrix[self.snake_pointers[-1][0]][self.snake_pointers[-1][1]] = 0
                return True
            return False
        else:
            if self.count % 5 == 0:
                return True
            return False

    def move_snake(self, dir: Dir):
        print(f"Moving snake to {dir}")

        self.append_point(dir)
        self.count += 1

        if not self.check_if_snake_size_will_be_increased():
            self.snake_pointers.popleft()

        self.print_snake_pointer()

    def print_snake_pointer(self):
        print(self.snake_pointers)
