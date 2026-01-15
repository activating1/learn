from .service import *
from .repositories import *
from .appointment_platform import AppointmentPlatform

doctor_repository = DoctorRepository()
doctor_service = DoctorService(doctor_repository=doctor_repository)

doctor1 = Doctor(name="Doctor1", speciality="Cardiologist")
doctor2 = Doctor(name="Doctor2", speciality="Cardiologist")
doctor3 = Doctor(name="Doctor3", speciality="General Physician")

patient_repository = PatientRepository()
patient_service = PatientService(patient_repository=patient_repository)

patient1 = Patient(name="Patient1")
patient2 = Patient(name="Patient2")
patient3 = Patient(name="Patient3")

availability_repository = AvailabilityRepository()
doctor1_slots = [
    AvailabilitySlot(doctor=doctor1, day=date.today(), slot="9am"),
    AvailabilitySlot(doctor=doctor1, day=date.today(), slot="10am"),
    AvailabilitySlot(doctor=doctor1, day=date.today(), slot="11am")
    ]
doctor2_slots = [
    AvailabilitySlot(doctor=doctor2, day=date.today(), slot="9:30am"),
    AvailabilitySlot(doctor=doctor2, day=date.today(), slot="10:30am"),
    AvailabilitySlot(doctor=doctor2, day=date.today(), slot="11:30am")
    ]
doctor3_slots = [
    AvailabilitySlot(doctor=doctor3, day=date.today(), slot="9:30pm"),
    AvailabilitySlot(doctor=doctor3, day=date.today(), slot="10:30pm"),
    AvailabilitySlot(doctor=doctor3, day=date.today(), slot="11:30pm")
    ]

booking_repository = BookingRepository()

slot_service = SlotService(
    booking_repository=booking_repository,
    availability_repository=availability_repository
)


""" -------------------------------------------- """

platform = AppointmentPlatform(
    slot_service=slot_service,
    patient_service=patient_service,
    doctor_service=doctor_service
)

platform.register_doctor(doctor1)
platform.register_doctor(doctor2)
platform.register_doctor(doctor3)
platform.register_patient(patient1)
platform.register_patient(patient2)
platform.register_patient(patient3)
platform.add_availability(availability_slots=doctor1_slots+doctor2_slots+doctor3_slots)


