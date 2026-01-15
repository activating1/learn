import threading
from collections import defaultdict

from cosell.org.parking_lot.models import Spot, SpotStatus


class SpotRepository:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        self.spots = defaultdict(dict)
        self.spot_locks = {}

    def get_spot_lock(self, spot_id):
        if spot_id not in self.spot_locks:
            with self._creation_lock:
                if spot_id not in self.spot_locks:
                    self.spot_locks[spot_id]= threading.Lock()

        return self.spot_locks.get(spot_id)

    def add_a_spot(self, vehicle_type, level, spot_id):
        spot_lock = self.get_spot_lock(spot_id)

        with spot_lock:
            if spot_id in self.spots:
                raise Exception("Spot with same id already exists")
            spot = Spot(
                id=spot_id,
                level=level,
                vehicle_type=vehicle_type,
                status=SpotStatus.FREE
            )
            self.spots[vehicle_type][spot_id]= spot
            return spot

    def get_all_available_spot(self, vehicle_type):
        all_free_spots = [spot for spot in self.spots[vehicle_type].values() if spot.status == SpotStatus.FREE]

        return all_free_spots

    def get_nearset_spot(self, vehicle_type) -> Spot | None:
        free_spots = self.get_all_available_spot(vehicle_type)
        free_spots.sort(key=lambda x:x.level)

        if free_spots:
            return free_spots[0]

        return None


