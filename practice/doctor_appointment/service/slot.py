from ..repositories import *


class SlotService:
    def __init__(self, availability_repository, booking_repository: BookingRepository):
        self.availability_repository: AvailabilityRepository = availability_repository
        self.booking_repository: BookingRepository = booking_repository

    def add_availability(self, availability_slots: list[AvailabilitySlot]):
        for availability_slot in availability_slots:
            self.availability_repository.add_availability(availability=availability_slot)

    def get_doctor_availability_for_a_day(self, doctor, day):
        availability_slots = self.availability_repository.get_all_availability_for_a_day(doctor, day)
        bookings = self.booking_repository.get_all_bookings_for_a_doctor_on_a_day(doctor, day)

        slot_to_bookings = {
            booking.slot: booking
            for booking in bookings
        }

        return [
            {
                "Doctor": doctor,
                "day": day,
                "slot": availability_slot.slot,
                "status": "Booked" if slot in slot_to_bookings else "Available"
            }
            for availability_slot in availability_slots
        ]

    def book_a_slot(self, booking: Booking):
        self.booking_repository.add_booking(booking)

    def cancel_a_booking(self, booking_id):
        self.booking_repository.cancel_booking(booking_id)


