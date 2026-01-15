from .service import *
from .strategies.rank_strategy import *

class AppointmentPlatform:
    def __init__(self, patient_service, slot_service, doctor_service):
        self.patient_service: PatientService = patient_service
        self.doctor_service: DoctorService = doctor_service
        self.slot_service: SlotService = slot_service

    def register_patient(self, patient):
        self.patient_service.register_patient(patient)

    def register_doctor(self, doctor):
        self.doctor_service.register_doctor(doctor)

    def add_availability(self, availability_slots: list[AvailabilitySlot]):
        self.slot_service.add_availability(availability_slots)

    def get_slots_of_all_doctors(self, speciality, day, rank_strategy: SlotRankStrategy):
        specialist_doctors = self.doctor_service.get_doctors_by_speciality(speciality)

        available_slots = []
        for doctor in specialist_doctors:
            available_slots += self.slot_service.get_doctor_availability_for_a_day(doctor=doctor, day=day)

        return rank_strategy.rank(results=available_slots)

    def get_all_bookings_for_a_doctor_for_a_day(self, doctor, day):

