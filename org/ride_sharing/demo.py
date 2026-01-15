"""
The ride sharing service should allow passengers to request rides and drivers to accept and fulfill those ride requests.
Passengers should be able to specify their pickup location, destination, and desired ride type (e.g., regular, premium).
Drivers should be able to see available ride requests and choose to accept or decline them.
The system should match ride requests with available drivers based on proximity and other factors.
The system should calculate the fare for each ride based on distance, time, and ride type.
The system should handle payments and process transactions between passengers and drivers.
The system should provide real-time tracking of ongoing rides and notify passengers and drivers about ride status updates.
The system should handle concurrent requests and ensure data consistency.

"""
from cosell.org.ride_sharing.driver_ride_service import DriverRideService
from cosell.org.ride_sharing.repositories import RideRepository, UserRepository, DriverRepository
from cosell.org.ride_sharing.ride_sharing import RideSharing
from cosell.org.ride_sharing.models import *


def create_ride_share_app():
    ride_repository = RideRepository()
    user_repository = UserRepository()
    driver_repository = DriverRepository()

    return RideSharing(
        ride_repository=ride_repository, driver_repository=driver_repository, user_repository=user_repository
    ), DriverRideService(
        ride_repository=ride_repository
    )


user1 = User(id=1, name="Nikhil", current_location=Coordinate(x=0,y=0))
user2 = User(id=2, name="Parag", current_location=Coordinate(x=0,y=2))

driver1 = Driver(id=1, name="Driver1", current_location=Coordinate(x=0,y=1), status=DriverStatus.IDLE)
driver2 = Driver(id=2, name="Driver2", current_location=Coordinate(x=1,y=2), status=DriverStatus.IDLE)

# user request a ride
app, driver_app = create_ride_share_app()

app.add_user(user2)
app.add_user(user1)
app.add_driver(driver1)
app.add_driver(driver2)

ride_request1 = RideRequest(
        id=1,
        pickup=user1.current_location,
        destination=Coordinate(x=5, y=5),
        ride_type=RideType.PREMIUM,
        passenger=user1,
        status=RideRequestStatus.REQUESTED,
        payment_method=PaymentMethod.CASH,
        created_at=datetime.now()
    )

ride_request2 = RideRequest(
        id=1,
        pickup=user2.current_location,
        destination=Coordinate(x=4, y=4),
        ride_type=RideType.PREMIUM,
        passenger=user2,
        status=RideRequestStatus.REQUESTED,
        payment_method=PaymentMethod.CARD,
        created_at=datetime.now()
    )

estimate_fare1 = app.get_estimated_fare(ride_request=ride_request1)
print("Estimated fare for ride 1", estimate_fare1)
app.request_a_ride(
    ride_request=ride_request1
)
estimate_fare2 = app.get_estimated_fare(ride_request=ride_request2)
print("Estimated fare for ride 2", estimate_fare2)
app.request_a_ride(
    ride_request=ride_request2
)
driver1_relevant_requests = driver_app.get_relevant_ride_requests(driver=driver1)
print("Relevant request for Driver 1", driver1_relevant_requests)

driver2_relevant_requests = driver_app.get_relevant_ride_requests(driver=driver2)
print("Relevant request for Driver 2", driver2_relevant_requests)

print("Driver1 status is ", driver1.status)
print("Driver2 status is ", driver2.status)

ride1 = driver_app.accept_a_ride(ride_request=driver1_relevant_requests[0], driver=driver1, amount=estimate_fare1)
ride2 = driver_app.accept_a_ride(ride_request=driver2_relevant_requests[0], driver=driver2, amount=estimate_fare2)

print("After accepting ride")
print("Driver1 status is ", driver1.status)
print("Driver2 status is ", driver2.status)

print(driver_app.get_currently_active_ride(driver1))
print(driver_app.get_currently_active_ride(driver2))

print("Ride verified, ")

driver_app.verify_a_ride(ride1, driver1)
driver_app.verify_a_ride(ride2, driver2)

print("Ride1 status and Driver 1 status", ride1.status, driver1.status)
print("Ride2 status and Driver 2 status", ride2.status, driver2.status)

print("Ride completed")
driver_app.complete_a_ride(ride1, driver1)
driver_app.complete_a_ride(ride2, driver2)

print("Ride1 status and Driver 1 status", ride1.status, driver1.status)
print("Ride2 status and Driver 2 status", ride2.status, driver2.status)

