class Player:
    def __init__(self, color):
        self.color = color

    @abstractmethod
    def move(self):
        pass


class HumanPlayer(Player):
    def move(self):
        # take input
        print("Which piece do you want to move?")
        x = int(input("type x index of source piece"))
        y = int(input("type y index of source piece"))
        a = int(input("type x index of des location"))
        b = int(input("type y index of des location"))

        str_loc = (x, y)
        des_loc = (a, b)


class BotPlayer(Player):
    def move(self):
        # his own move strategy
        pass

