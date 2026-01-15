from math import sqrt
import threading

from cosell.org.ride_sharing.models import RideRequest, Driver, DriverStatus, RideRequestStatus, RideStatus
from cosell.org.ride_sharing.repositories import RideRepository


class DriverRideService:
    _global_lock = threading.Lock()
    def __init__(self, ride_repository: RideRepository):
        self.ride_repository = ride_repository
        self._ride_request_lock = {}

    def _calculate_distance_from_driver_location_to_pickup(self, ride_request: RideRequest, driver: Driver):
        pickup = ride_request.pickup

        return sqrt(pow(pickup.x-driver.current_location.x, 2) + (pow(pickup.y-driver.current_location.y, 2)))

    def get_relevant_ride_requests(self, driver: Driver):
        # ideally this should have been fetched from a separate ride matcher algo.
        available_requests = self.ride_repository.get_all_pending_ride_requests()
        relevant_requests = []
        for request in available_requests:
            if self._calculate_distance_from_driver_location_to_pickup(ride_request=request, driver=driver) <2:
                relevant_requests.append(request)

        return relevant_requests

    def _get_ride_request_lock(self, ride_request):
        if ride_request.id not in self._ride_request_lock:
            with self._global_lock:
                if ride_request.id not in self._ride_request_lock:
                    self._ride_request_lock[ride_request.id] = threading.Lock()
        return self._ride_request_lock[ride_request.id]

    def accept_a_ride(self, ride_request, driver, amount):
        ride_request_lock = self._get_ride_request_lock(ride_request=ride_request)
        with ride_request_lock:
            if ride_request.status != RideRequestStatus.REQUESTED:
                raise ValueError("Ride request is not in requested status")
            if driver.status != DriverStatus.IDLE:
                raise ValueError("Driver is not in idle status")
            ride = self.ride_repository.confirm_ride_request(ride_request_id=ride_request.id, driver=driver, amount=amount)
            driver.status = DriverStatus.PICKING_PASSENGER
            return ride


    def verify_a_ride(self, ride, driver):
        ride_request_lock = self._get_ride_request_lock(ride_request=ride.ride_request)
        with ride_request_lock:
            if ride.status != RideStatus.RIDE_ACCEPTED:
                raise ValueError("Ride is not in accepted status")
            if driver.status != DriverStatus.PICKING_PASSENGER:
                raise ValueError("Driver is not in picking passenger status")
            ride.status = RideStatus.RIDE_STARTED
            driver.status = DriverStatus.RIDING

    def complete_a_ride(self, ride, driver):
        ride_request_lock = self._get_ride_request_lock(ride_request=ride.ride_request)
        with ride_request_lock:
            if ride.status != RideStatus.RIDE_STARTED:
                raise ValueError("Ride is not in started status")
            if driver.status != DriverStatus.RIDING:
                raise ValueError("Driver is not in riding status")
