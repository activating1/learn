"""
The parking lot should have multiple levels, each level with a certain number of parking spots.
The parking lot should support different types of vehicles, such as cars, motorcycles, and trucks.
Each parking spot should be able to accommodate a specific type of vehicle.
The system should assign a parking spot to a vehicle upon entry and release it when the vehicle exits.
The system should track the availability of parking spots and provide real-time information to customers.
The system should handle multiple entry and exit points and support concurrent access.
"""
from cosell.org.parking_lot.parking_lot import ParkingLotService
from cosell.org.parking_lot.parking_service import *
from cosell.org.parking_lot.booking_service import *
from cosell.org.parking_lot.booking_repository import *
from cosell.org.parking_lot.payment_repository import PaymentRepository
from cosell.org.parking_lot.spot_repository import *
from cosell.org.parking_lot.models import *


def create_app():
    booking_repository = BookingRepository()
    spot_repository = SpotRepository()
    payment_repository = PaymentRepository()

    return ParkingLotService(
        booking_repository=booking_repository,
        spot_repository=spot_repository,
        payment_repository=payment_repository
    )


app = create_app()

nikhil_user = User(id=1, name="Nikhil")
parag_user = User(id=1, name="Parag")


spot1 = app.add_a_spot(level=1, spot_id=1, vehicle_type=VehicleType.TRUCK)
spot2 = app.add_a_spot(level=1, spot_id=2, vehicle_type=VehicleType.TRUCK)
spot3 = app.add_a_spot(level=1, spot_id=3, vehicle_type=VehicleType.BIKE)
spot4 = app.add_a_spot(level=1, spot_id=4, vehicle_type=VehicleType.BIKE)
spot5 = app.add_a_spot(level=1, spot_id=5, vehicle_type=VehicleType.CAR)
spot6 = app.add_a_spot(level=1, spot_id=6, vehicle_type=VehicleType.CAR)

print("Available booking for Truck", app.get_all_available_spots(VehicleType.TRUCK))
print("Available booking for CAR", app.get_all_available_spots(VehicleType.CAR))
print("Available booking for Bike", app.get_all_available_spots(VehicleType.BIKE))

booking1 = app.book_a_spot(
    Booking(
        id=1,
        spot=spot1,
        user=nikhil_user,
        amount=5,
        created_at=datetime.now(),
        status=BookingStatus.PAYMENT_PENDING
    )
)

print("Available booking for Truck", app.get_all_available_spots(VehicleType.TRUCK))

booking2 = app.book_a_spot(
    Booking(
        id=2,
        spot=spot3,
        user=nikhil_user,
        amount=5,
        created_at=datetime.now(),
        status=BookingStatus.PAYMENT_PENDING
    )
)
print("Available booking for CAR", app.get_all_available_spots(VehicleType.BIKE))

print("Completing bookings")
app.complete_a_booking(booking=booking1)

print("Available booking for Truck", app.get_all_available_spots(VehicleType.TRUCK))

app.complete_a_booking(booking=booking1)
print("Available booking for CAR", app.get_all_available_spots(VehicleType.CAR))