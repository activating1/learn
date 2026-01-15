import threading

from cosell.org.parking_lot.models import Booking, SpotStatus


class BookingRepository:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        self.bookings = {}
        self.booking_lock = threading.Lock()

    def add_a_booking(self, booking: Booking):
        with self.booking_lock:
            if booking.id in self.bookings:
                raise Exception("Booking with similar id already present.")
            self.bookings[booking.id] = booking
            booking.spot.status = SpotStatus.BOOKED
        return booking

    def complete_a_booking(self, booking):
        with self.booking_lock:
            booking.spot.status = SpotStatus.FREE

