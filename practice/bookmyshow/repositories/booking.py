from ..models import *
from collections import defaultdict
from datetime import datetime


class BookingRepository:
    def __init__(self):
        self.bookings = {}
        self.bookings_by_show = defaultdict(list)

    def add_booking(self, booking: Booking):
        self.bookings[booking.id] = booking
        self.bookings[booking.show].append(booking)

    def get_all_show_booking(self, show: Show) -> list[Booking]:
        return self.bookings[show]

    def get_booking(self, booking_id) -> Booking:
        return self.bookings[booking_id]
