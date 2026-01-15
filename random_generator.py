"""Coding round: Given a range (x, y), create a random number generator using an array and a custom shuffle function."""
import random


class RandomNumberGen:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.arr = [i for i in range(x, y + 1)]
        self.index = 0
        self.custom_shuffle()

    def custom_shuffle(self):
        """Fisher-Yates shuffle - guarantees uniform distribution."""
        for i in range(len(self.arr) - 1, 0, -1):
            j = random.randint(0, i)  # Pick from 0 to i only
            self.arr[i], self.arr[j] = self.arr[j], self.arr[i]

    def get_next(self):
        if self.index >= len(self.arr):  # Fixed: >= not >
            self.custom_shuffle()
            self.index = 0

        ele = self.arr[self.index]
        self.index += 1
        return ele


# Test
if __name__ == "__main__":
    rng = RandomNumberGen(10, 15)
    print("Generated numbers:", [rng.get_next() for _ in range(20)])

