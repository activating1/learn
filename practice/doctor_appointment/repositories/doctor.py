from ..models import *
from collections import defaultdict


class DoctorRepository:
    def __init__(self):
        self.doctors = {}
        self.doctors_by_speciality = defaultdict()

    def register_doctor(self, doctor: Doctor):
        self.doctors[doctor.id] = doctor
        self.doctors[doctor.speciality].apppend(doctor)

    def get_doctor(self, doctor_id):
        return self.doctors.get(doctor_id)

    def get_doctors_by_speciality(self, speciality):
        return self.doctors.get(speciality)

    def add_rating_to_a_doctor(self, doctor_id, rating):
        doctor = self.doctors[doctor_id]
        doctor.rating_sum += rating
        doctor.rating_num += 1

