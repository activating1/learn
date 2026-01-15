from cosell.org.parking_lot.spot_repository import SpotRepository


class ParkingService:
    def __init__(self, slot_repository):
        self.slot_repository: SpotRepository = slot_repository

    def add_a_slot(self, vehicle_type, spot_id, level):
        return self.slot_repository.add_a_spot(vehicle_type=vehicle_type, spot_id=spot_id, level=level)
        print(f"Spot with {spot_id} and level: {level} for {vehicle_type} added successfully.")

    def get_all_free_spots(self, vehicle_type):
        return self.slot_repository.get_all_available_spot(vehicle_type)