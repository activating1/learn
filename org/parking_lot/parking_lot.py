import threading
import uuid

from cosell.org.parking_lot.booking_service import BookingService
from cosell.org.parking_lot.models import Payment, BookingStatus, SpotStatus
from cosell.org.parking_lot.parking_service import ParkingService
from cosell.org.parking_lot.payment_service import PaymentService


class ParkingLotService:
    def __init__(self, booking_repository, spot_repository, payment_repository):
        self.parking_service = ParkingService(spot_repository)
        self.booking_service = BookingService(booking_repository)
        self.payment_service = PaymentService(payment_repository=payment_repository)
        self._global_lock = threading.Lock()

    def add_a_spot(self, spot_id, level, vehicle_type):
        return self.parking_service.add_a_slot(vehicle_type, spot_id, level)

    def get_all_available_spots(self, vehicle_type):
        return self.parking_service.get_all_free_spots(vehicle_type=vehicle_type)

    def book_a_spot(self, booking):
        with self._global_lock:
            if booking.spot.status == SpotStatus.BOOKED:
                raise Exception("Spot not available")
            
            booking = self.booking_service.add_a_booking(booking=booking)

            # make payment
            self.payment_service.make_a_payment(payment=Payment(
                uuid=uuid.uuid4(),
                booking=booking,
                amount=booking.amount,
            ))
            booking.status = BookingStatus.ACTIVE
            return booking

    def complete_a_booking(self, booking):
        self.booking_service.complete_a_booking(booking=booking)
