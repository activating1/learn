from ..repositories import *


class DoctorService:
    def __init__(self, doctor_repository: DoctorRepository):
        self.doctor_repository = doctor_repository

    def register_doctor(self, doctor: Doctor):
        self.doctor_repository.register_doctor(doctor)

    def get_doctor(self, doctor_id) -> Doctor:
        return self.doctor_repository.get_doctor(doctor_id)

    def get_doctors_by_speciality(self, speciality) -> list[Doctor]:
        return self.doctor_repository.get_doctors_by_speciality(speciality)

    def rate_a_doctor(self, doctor, rating):
        self.doctor_repository.add_rating_to_a_doctor(doctor_id=doctor.id, rating=rating)
