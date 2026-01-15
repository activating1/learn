from ..repositories import *


class TheaterService:
    def __init__(self, theater_repository: TheaterRepository):
        self.theater_repository: TheaterRepository = theater_repository

    def register_theater(self, theater):
        self.theater_repository.register_theater(theater)

    def add_screen(self, theater_id, screen: Screen):
        self.theater_repository.register_screen(theater_id, screen)

