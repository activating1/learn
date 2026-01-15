from ..models import *
from collections import defaultdict


class PatientRepository:
    def __init__(self):
        self.patient = {}

    def register_patient(self, patient: Patient):
        self.patient[patient.id] = patient

    def get_patient(self, patient_id):
        return self.patient.get(patient_id)




