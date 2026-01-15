"""
The elevator system should consist of multiple elevators serving multiple floors.
Each elevator should have a capacity limit and should not exceed it.
Users should be able to request an elevator from any floor and select a destination floor.
The elevator system should efficiently handle user requests and optimize the movement of elevators to minimize waiting time.
The system should prioritize requests based on the direction of travel and the proximity of the elevators to the requested floor.
The elevators should be able to handle multiple requests concurrently and process them in an optimal order.
The system should ensure thread safety and prevent race conditions when multiple threads interact with the elevators.

"""
import threading

from zzzz.elevator.elevator_service import *
from zzzz.elevator.models import *

service = ElevatorService()
service.register_elevator(Elevator(name="1"))
service.register_elevator(Elevator(name="2"))

service.request_a_elevator(Request(start=2, destination=5))
service.request_a_elevator(Request(start=3, destination=9))
service.request_a_elevator(Request(start=1, destination=3))
service.request_a_elevator(Request(start=8, destination=0))

service.process_requests()
