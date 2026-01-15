from cosell.org.ride_sharing.models import RideRequest
from cosell.org.ride_sharing.repositories import RideRepository, DriverRepository, UserRepository


class RideService:
    def __init__(self, ride_repository: RideRepository):
        self.ride_repository = ride_repository

    def request_a_ride(self, ride_request: RideRequest):
        self.ride_repository.add_request_ride(ride_request=ride_request)
        print(f"Ride Requested successfully. Ride ID: {ride_request.id}")

    # def get_all_ride_requests(self, ):