
"""
Design Meeting Room Booking System
Requirements:

Multiple meeting rooms in a building
Add meeting rooms with capacity
Book a room for a time slot
Same room can be re-booked after the slot ends
Choose optimal room based on participant count
Send notification after scheduling
Add meeting to calendar of host and participants
Handle concurrent booking (locking to prevent double booking)

Building has multiple Meeting Room, you can add

User
- id
- name
- calender

Meeting
- id
- name
- host
- participant


Room
- id
- capacity

Room repository

RoomBookingSystem
- add meeting room with capcity
- book room time slot -> handle concurrency and find optimal room

# release event -> notification service

NotificationService
- user repo
- send notification

"""
from .models import *
from .booking_system import *
from .room_repository import *
from .notification_service import *
def create_booking_app():
    room_repository = RoomRepository()
    notification_service = NotificationService()
    app = BookingService(room_repository=room_repository, notification_service=notification_service)

app =