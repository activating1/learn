import threading
import time
from concurrent.futures.thread import ThreadPoolExecutor
from queue import Queue
from .models import *


class ElevatorWorker:
    def __init__(self, elevator):
        self.elevator: Elevator = elevator

    def open_elevator_gate_if_this_is_destination(self):
        if self.elevator.check_if_current_position_is_in_destination_floors():
            self.elevator.destination_floors.remove(self.elevator.current_position)
            print(f"Opening Lift gate, Floor: {self.elevator.current_position}")

    def process_request(self):
        while True:
            with self.elevator.condition:
                while not self.elevator.destination_floors:
                    print(f"Elevator {self.elevator.name} is waiting for next request, Status=IDLE")
                    self.elevator.condition.wait()

            time.sleep(1)

            next_destination_floor = self.elevator.destination_floors[0]

            if self.elevator.current_position < next_destination_floor:
                print(f"Elevator {self.elevator.name} is moving UP towards {next_destination_floor} from {self.elevator.current_position}")
                self.elevator.current_position += 1
            elif self.elevator.current_position > next_destination_floor:
                print(f"Elevator {self.elevator.name} is moving Down towards {next_destination_floor} from {self.elevator.current_position}")
                self.elevator.current_position -= 1

            self.open_elevator_gate_if_this_is_destination()


class ElevatorService:
    def __init__(self):
        self.elevators: list[Elevator] = []

    def register_elevator(self, elevator: Elevator):
        self.elevators.append(elevator)

    def get_nearest_elevator(self, destination):
        nearest_elevator = None
        nearest_elevator_location = 10000

        for elevator in self.elevators:
            if abs(elevator.current_position-destination) < abs(nearest_elevator_location-destination):
                nearest_elevator = elevator
                nearest_elevator_location = elevator.current_position
        return nearest_elevator

    def request_a_elevator(self, request: Request):
        # while you are adding a new request you should add in a queue, whose lift can manage to fulfil it.
        # We should figure out selection strategy. based on current location of elevator and
        # where it is going. and then based on that we should push the request in its queue.
        # for now i am assigning request to whoever is the nearest to me.
        # selection logic is not correct.

        nearest_elevator = self.get_nearest_elevator(destination=request.start)
        nearest_elevator.destination_floors.append(request.start)
        nearest_elevator.destination_floors.append(request.destination)
        nearest_elevator_condition: threading.Condition = nearest_elevator.condition

        with nearest_elevator_condition:
            nearest_elevator_condition.notify()

    def process_requests(self):
        with ThreadPoolExecutor(max_workers=len(self.elevators)) as executor:
            for elevator in self.elevators:
                executor.submit(ElevatorWorker(elevator=elevator).process_request)





