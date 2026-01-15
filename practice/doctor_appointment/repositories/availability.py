from ..models import *
from collections import defaultdict


class AvailabilityRepository:
    def __init__(self):
        self.doctor_availability = defaultdict(list)
        self.doctor_availability_partitioned_by_day_and_doctor = defaultdict(list)

    def add_availability(self, availability: AvailabilitySlot):
        self.doctor_availability[availability.doctor].append(availability)
        self.doctor_availability_partitioned_by_day_and_doctor[(availability.doctor.id, availability.day)].append(availability)

    def get_all_availability_for_a_day(self, doctor, day)-> list[AvailabilitySlot]:
        return self.doctor_availability_partitioned_by_day_and_doctor[(doctor.id, day)]

