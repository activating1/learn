from cosell.org.ride_sharing.driver_service import DriverService
from cosell.org.ride_sharing.fare_calculator_service import FareCalculatorService
from cosell.org.ride_sharing.models import RideRequest
from cosell.org.ride_sharing.ride_service import RideService
from cosell.org.ride_sharing.user_service import UserService


class RideSharing:
    def __init__(self, ride_repository, driver_repository, user_repository):
        self.ride_service = RideService(ride_repository=ride_repository)
        self.user_service = UserService(user_repository=user_repository)
        self.driver_service = DriverService(driver_repository=driver_repository)
        self.fare_estimator_service = FareCalculatorService()

    def get_estimated_fare(self, ride_request: RideRequest):
        return self.fare_estimator_service.estimate_fare_for_a_ride(ride_request=ride_request)

    def request_a_ride(self, ride_request):
        return self.ride_service.request_a_ride(ride_request=ride_request)

    def add_user(self, user):
        self.user_service.add_user(user)
        return user

    def add_driver(self, driver):
        self.driver_service.add_driver(driver=driver)
        return driver

