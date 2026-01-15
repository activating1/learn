from cosell.org.parking_lot.models import Booking, SpotStatus


class BookingService:
    def __init__(self, booking_repository):
        self.booking_repository = booking_repository

    def add_a_booking(self, booking: Booking):
        return self.booking_repository.add_a_booking(booking)

    def complete_a_booking(self, booking: Booking):
        return self.booking_repository.complete_a_booking(booking)

    # def get_active_bookings_of_a_user(self, user):
    #
    # def get_completed_bookings_of_a_user(self, user):
    #