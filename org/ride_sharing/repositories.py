from datetime import datetime

from cosell.org.ride_sharing.models import RideRequestStatus, Ride, RideStatus


class RideRepository:
    def __init__(self):
        self.rides = {}
        self.ride_requests = {}

    def add_request_ride(self, ride_request):
        self.ride_requests[ride_request.id] = ride_request

    def add_ride(self, ride):
        self.rides[ride.id] = ride

    def get_ride_request_by_id(self, ride_request_id):
        return self.ride_requests.get(ride_request_id)

    def cancel_ride_request(self, ride_request_id):
        ride_request = self.get_ride_request_by_id(ride_request_id=ride_request_id)
        ride_request.status = RideRequestStatus.CANCELLED

    def confirm_ride_request(self, ride_request_id, amount, driver):
        ride_request = self.get_ride_request_by_id(ride_request_id=ride_request_id)
        ride_request.status = RideRequestStatus.ACCEPTED_BY_DRIVER

        ride = Ride(
            id=len(self.ride_requests)+1,
            ride_request=ride_request,
            driver=driver,
            created_at=datetime.now(),
            amount=amount,
            status=RideStatus.RIDE_ACCEPTED
        )
        self.add_ride(ride=ride)
        return ride

    def get_all_pending_ride_requests(self):
        ride_requests = []
        for id, ride_request in self.ride_requests.items():
            if ride_request.status == RideRequestStatus.REQUESTED:
                ride_requests.append(ride_request)

        return ride_requests

    def get_currently_active_rides(self):
        active_rides = {}
        for ride in self.rides.values():
            active_rides[ride.driver.id] = ride

        return active_rides

class UserRepository:
    def __init__(self):
        self.users = {}

    def add_a_user(self, user):
        self.users[user.id] = user
        return user

    def get_user_by_id(self, user_id):
        # will handle exception as well
        return self.users[user_id]


class DriverRepository:
    def __init__(self):
        self.drivers = {}

    def add_a_driver(self, driver):
        self.drivers[driver.id] = driver
        return driver

    def get_driver_by_id(self, driver_id):
        # will handle exception as well
        return self.drivers[driver_id]



