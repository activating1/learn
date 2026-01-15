from .models import *
import threading


class RoomRepository:
    def __init__(self):
        self.rooms: list[Room] = []
        self.meetings: list[Meeting] = []
        self.room_to_meetings = {} # index
        # assume we index room on their indexes

    def get_available_room_atleast_with_capacity(self, capacity, from_time, end_time):
        available_rooms = []
        already_booked_rooms = self.get_booked_rooms(from_time, end_time)
        for room in self.rooms:
            if room not in already_booked_rooms and room.capacity >= capacity:
                available_rooms.append(room)

        return available_rooms

    def get_booked_rooms(self, from_time, end_time):
        booked_rooms = []
        for meeting in self.meetings:
            if end_time > meeting.from_time >= from_time or from_time < meeting.end_time <= end_time:
                booked_rooms.append(meeting.room)

        return booked_rooms

    def add_room(self, room):
        self.rooms.append(room)
        return room

    def add_meeting(self, name, host, participant, from_time, end_time, room):
        meeting = Meeting(id=len(self.meetings)+1, name=name, host=host, participant=participant, from_time=from_time, end_time=end_time, room=room)
        self.meetings.append(meeting)
        return meeting
