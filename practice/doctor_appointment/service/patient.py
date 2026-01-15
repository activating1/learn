from ..repositories import *


class PatientService:
    def __init__(self, patient_repository):
        self.patient_repository: PatientRepository = patient_repository

    def register_patient(self, patient):
        self.patient_repository.register_patient(patient)
