import threading
from .models import *
from .room_repository import *


class BookingService:
    cls._instance = None
    cls.lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with set.lock:
                if cls._instance is None:
                    cls._instance = super().__new__()
        return cls._instance

    def __init__(self, room_repository: RoomRepository, notification_service):
        if getattr(self, "initialised"):
            return

        self.room_repository = room_repository
        self.booking_lock = threading.Lock()
        self.notification_service = notification_service
        self.initialised = True

    def add_room(self, room: Room):
        self.room_repository.add_room(room)
        return room

    def book_meeting(self, meeting_name: str, host: User, participants: list[User], from_time, end_time):
        if host in participants:
            participants.remove(host)

        # participant should also not have duplicate entries
        with self.booking_lock:
            total_people_required = len(participants) + 1
            available_rooms = self.room_repository.get_available_room_atleast_with_capacity(total_people_required, from_time, end_time)
            if not available_rooms:
                print("No room are available between this time", from_time, end_time)
                return
            first_available_room = available_rooms[0]
            meeting = self.room_repository.add_meeting(name=meeting_name, host=host, participant=participants, from_time=from_time, end_time=end_time, room=first_available_room)
            print("Meeting booked successfully", meeting)
            self.notification_service.send_notification(meeting)

        return meeting

    def get_user_calender(self, user):




