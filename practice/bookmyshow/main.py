from .repositories import *
from .service import *


class MovieBookingSystem:
    def __init__(self, booking_service, show_service, theater_service, user_service):
        self.booking_service = booking_service
        self.show_service: ShowService = show_service
        self.theater_service: TheaterService = show_service
        self.user_service = user_service

    def register_theater(self, theater):
        self.theater_service.register_theater(theater)

    def add_screen(self, theater, screen):
        self.theater_service.add_screen(theater.id, screen)


    def get_list_of_theaters_with_shows(self, movie: Movie, day=None):
        return self.show_service.get_list_of_theater_with_Shows(movie=movie, day=day)


    def get_seats(self, show_id):
        show = self.show_service.get_show(show_id)
        show_seats = show.screen.seats

        booked_seats = self.booking_service.
