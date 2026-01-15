import threading

from cosell.org.ride_sharing.models import RideRequest, RideType


class FareCalculatorService:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def estimate_fare_for_a_ride(self, ride_request: RideRequest):
        # calculate the fare for each ride based on distance, time, and ride type.
        # time factor we can also utilise, avoiding it for time being.

        base_fare_per_unit_of_distance = 1 if ride_request.status == RideType.REGULAR else 5
        return base_fare_per_unit_of_distance*ride_request.distance
