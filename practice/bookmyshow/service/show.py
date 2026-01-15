from ..repositories import *


class ShowService:
    def __init__(self, show_repository):
        self.show_repository: ShowRepository = show_repository

    def get_list_of_theater_with_Shows(self, movie: Movie, day=None):
        return self.show_repository.get_all_shows_grouped_by_theater_for_movie(
            movie=movie, day=day or datetime.now().date()
        )

    def get_show(self, show_id):
        return self.show_repository.get_show(show_id)

