from .repositories import *



class BookingService:
    def __init__(self, booking_repository):
        self.booking_repository: BookingRepository = booking_repository

    def create_booking(self, booking):
        # this lock the entities and then create a booking object

    def confirm_booking(self, booking_id, payment_type):
        # payment type use karke paymentprocessor factory ko call karo aur processor nikalo
        # and then passt he booking instance in it.
        # this then makes the payment and then make the booking confirmed.
        # strategy = payment_strategy_factory.get_payment_processor(payment_type)
        # strategy.pay(booking)