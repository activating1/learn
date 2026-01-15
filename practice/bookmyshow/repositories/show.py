from ..models import *
from collections import defaultdict
from datetime import datetime


class ShowRepository:
    def __init__(self):
        self.movie_shows = {}
        self.movie_shows_by_screen_and_day = defaultdict(list)
        self.shows_by_movie_and_day = defaultdict(list)

    def add_movie_show(self, show: Show):
        self.movie_shows[show.id] = show
        self.movie_shows_by_screen_and_day[(show.screen, show.show_date)].append(show)
        self.shows_by_movie_and_day[(show.movie, show.show_date)].append(show)

    def get_show(self, show_id) -> Show:
        return self.movie_shows.get(show_id)

    def get_all_shows_grouped_by_theater_for_movie(self, movie, day: date):
        shows = self.shows_by_movie_and_day[(movie, day)]
        shows_grouped_by_theater = defaultdict(list)

        for show in shows:
            shows_grouped_by_theater[theater].append(show)
        return shows_grouped_by_theater

