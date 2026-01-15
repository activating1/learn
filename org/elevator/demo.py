"""
Multi-threaded Elevator System Demo

Architecture:
- 1 Request Processor Thread: Continuously processes incoming requests
- N Elevator Worker Threads: Each elevator operates independently
- Main Thread: Submits requests concurrently

Requirements:
- Multiple elevators serving multiple floors
- Capacity limits per elevator
- Efficient request handling with minimal waiting time
- Thread-safe operations preventing race conditions
- Proper waiting mechanism when all elevators are busy
"""
import time
from concurrent.futures.thread import ThreadPoolExecutor

from cosell.org.elevator.elevator import ElevatorService
from cosell.org.elevator.models import Elevator, Request, State


def main():
    print("=" * 60)
    print("ELEVATOR SYSTEM DEMO - Multi-threaded Architecture")
    print("=" * 60)
    
    # Initialize service
    elevator_service = ElevatorService()
    
    # Register elevators
    elevator_service.register_elevator(
        Elevator(
            id=1,
            max_limit=2,
            current_floor=0,
            status=State.IDLE
        )
    )
    elevator_service.register_elevator(
        Elevator(
            id=2,
            max_limit=2,
            current_floor=5,
            status=State.IDLE
        )
    )
    
    print(f"\n✓ Registered {elevator_service.total_elevator} elevators")
    
    # Start the service (spawns request processor + elevator worker threads)
    elevator_service.start()
    
    # Give threads time to start
    time.sleep(0.5)
    
    print("\n" + "=" * 60)
    print("SUBMITTING REQUESTS")
    print("=" * 60)
    
    # Define requests
    requests = [
        Request(current_floor=2, destination_floor=10),
        Request(current_floor=5, destination_floor=0),
        Request(current_floor=2, destination_floor=9),
        Request(current_floor=1, destination_floor=4),
        Request(current_floor=5, destination_floor=7),
        Request(current_floor=4, destination_floor=2),
    ]
    
    # Submit requests concurrently using multiple threads
    # This simulates multiple users calling elevators simultaneously
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures = [
            executor.submit(elevator_service.add_request, request) 
            for request in requests
        ]
        
        # Wait for all submissions to complete
        for future in futures:
            future.result()
    
    print("\n✓ All requests submitted")
    print("\n" + "=" * 60)
    print("PROCESSING REQUESTS (watch the magic happen!)")
    print("=" * 60 + "\n")
    
    # Wait for all requests to be processed
    # In a real system, you'd have a better way to track completion
    time.sleep(30)
    
    # Graceful shutdown
    print("\n" + "=" * 60)
    print("SHUTTING DOWN")
    print("=" * 60)
    elevator_service.stop()
    time.sleep(1)
    
    print("\n✓ Demo completed successfully!")


if __name__ == "__main__":
    main()

