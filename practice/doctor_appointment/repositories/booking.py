from ..models import *
from collections import defaultdict, deque


class BookingRepository:
    def __init__(self):
        self.bookings = {}
        self.booking_by_doctor_and_day = {}
        self.booking_index_on_slot = {}
        self.waitlist_booking_index_on_slot = defaultdict(lambda : deque())

    def confirm_booking(self, booking: Booking):
        booking.status = BookingStatus.CONFIRM

        self.bookings[booking.id] = booking
        self.booking_by_doctor[(booking.doctor.id, booking.day)].append(booking)
        self.booking_index_on_slot[(booking.doctor.id, booking.day, booking.slot)] = booking

    def add_to_waitlist(self, booking: Booking):
        booking.status = BookingStatus.WAITING

        waitlist_queue: deque = self.waitlist_booking_index_on_slot[(booking.doctor.id, booking.day, booking.slot)]
        waitlist_queue.append(booking)

    def get_booking(self, booking_id):
        return self.bookings[booking_id]

    def is_booking_available_on_slot(self, doctor: Doctor, day: date, slot: datetime):
        return self.bookings[(doctor.id, day, slot)]

    def get_all_bookings_for_a_doctor_on_a_day(self, doctor, day) -> list[Booking]:
        return self.booking_by_doctor_and_day.get((doctor, day))

    def cancel_booking(self, booking_id):
        booking = self.get_booking(booking_id)
        booking.status = BookingStatus.CANCELLED

        # update indexes
        self.booking_by_doctor_and_day[(booking.doctor.id, booking.day)].remove(booking)
        self.booking_index_on_slot[(booking.doctor.id, booking.day, booking.slot)] = None

        # confirm next waitlisted booking
        next_waitlist_booking_queue = self.waitlist_booking_index_on_slot[(booking.doctor.id, booking.day, booking.slot)]
        if next_waitlist_booking_queue:
            next_waitlist_booking = next_waitlist_booking_queue.popleft()
            self.confirm_booking(next_waitlist_booking)


