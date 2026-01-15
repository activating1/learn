from ..models import *


class TheaterRepository:
    def __init__(self):
        self.theaters = {}
        self.screen_index = {}

    def register_theater(self, theater: Theater):
        # update theater index
        self.theaters[theater.id] = theater

        # update screen index
        for screen in theater.screens:
            self.screen_index[screen.id] = screen

    def get_theater(self, theater_id) -> Theater:
        return self.theaters.get(theater_id)

    def register_screen(self, theater_id, screen: Screen):
        theater: Theater = self.get_theater(theater_id)
        theater.screens.append(screen)

        self.screen_index[screen.id] = screen

    def get_screen(self, screen_id):
        return self.screen_index.get(screen_id)


