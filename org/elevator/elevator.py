import threading
import time
from collections import defaultdict, deque
from queue import Queue, Empty

from cosell.org.elevator.models import State


class ElevatorService:
    """
    Multi-threaded Elevator Service with proper synchronization.
    
    Architecture:
    - 1 Request Processor Thread: Assigns requests to elevators
    - N Elevator Worker Threads: Each elevator runs independently
    - Uses Condition Variable to wait for available elevators
    """
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        
        # Elevator registry
        self.elevators = {}
        self.total_elevator = 0
        
        # Request queue (thread-safe)
        self.request_queue = Queue()
        
        # Synchronization primitives
        self.state_lock = threading.Lock()  # Protects all shared state
        self.elevator_available = threading.Condition(self.state_lock)  # Wait/notify for available elevators
        
        # State tracking
        self.state_to_elevators = defaultdict(list)
        self.elevator_in_use = 0
        
        # Per-elevator task queues
        self.elevator_task_queues = {}
        
        # Thread management
        self.running = False
        self.request_processor_thread = None
        self.elevator_threads = {}
        
        self._initialized = True

    def register_elevator(self, elevator):
        """Register an elevator and start its worker thread"""
        if elevator.id in self.elevators:
            raise Exception("Elevator already exists")
        
        with self.state_lock:
            self.elevators[elevator.id] = elevator
            self.state_to_elevators[State.IDLE].append(elevator)
            self.total_elevator += 1
            
            # Create task queue for this elevator
            self.elevator_task_queues[elevator.id] = Queue()

    def start(self):
        """Start the request processor and elevator worker threads"""
        if self.running:
            return
        
        self.running = True
        
        # Start request processor thread
        self.request_processor_thread = threading.Thread(
            target=self._request_processor_loop,
            name="RequestProcessor",
            daemon=True
        )
        self.request_processor_thread.start()
        print("✓ Request Processor Thread started")
        
        # Start elevator worker threads
        for elevator_id in self.elevators.keys():
            thread = threading.Thread(
                target=self._elevator_worker_loop,
                args=(elevator_id,),
                name=f"Elevator-{elevator_id}",
                daemon=True
            )
            thread.start()
            self.elevator_threads[elevator_id] = thread
            print(f"✓ Elevator {elevator_id} Worker Thread started")

    def stop(self):
        """Stop all threads gracefully"""
        self.running = False
        
        # Wake up request processor if waiting
        with self.elevator_available:
            self.elevator_available.notify_all()
        
        # Send stop signals to all elevators
        for queue in self.elevator_task_queues.values():
            queue.put(None)

    def add_request(self, request):
        """
        Thread-safe request addition.
        Called by external threads (e.g., ThreadPoolExecutor)
        """
        self.request_queue.put(request)
        print(f"✓ Request added to queue: {request}")

    def _request_processor_loop(self):
        """
        Main request processor thread.
        Waits for requests and assigns them to available elevators.
        """
        print("→ Request Processor Loop started")
        
        while self.running:
            try:
                # Get next request (blocking, with timeout)
                request = self.request_queue.get(timeout=1.0)
                
                print(f"\n→ Processing request: Floor {request.current_floor} → {request.destination_floor}")
                
                # Wait for an available elevator
                elevator = self._wait_for_available_elevator(request.current_floor)
                
                if elevator:
                    # Assign request to elevator
                    self._assign_request_to_elevator(elevator, request)
                    
            except Empty:
                # No requests, continue loop
                continue
            except Exception as e:
                print(f"✗ Error in request processor: {e}")

    def _wait_for_available_elevator(self, request_floor):
        """
        Wait for an available elevator using Condition Variable.
        This is the KEY synchronization mechanism!
        """
        with self.elevator_available:
            while self.running:
                # Try to find a free elevator
                free_elevators = self._get_free_elevators_near_floor(request_floor)
                
                if free_elevators:
                    elevator = free_elevators[0]
                    
                    # Mark elevator as in-use
                    self._mark_elevator_busy(elevator)
                    
                    print(f"✓ Assigned Elevator {elevator.id} (at floor {elevator.current_floor})")
                    return elevator
                
                # No free elevators - WAIT for notification
                print(f"⏳ No free elevators. Waiting... ({self.elevator_in_use}/{self.total_elevator} busy)")
                self.elevator_available.wait()  # BLOCKS HERE until notified
        
        return None

    def _get_free_elevators_near_floor(self, floor):
        """Get free elevators sorted by distance (must be called with state_lock held)"""
        elevator_list = []
        for elevator in self.state_to_elevators.get(State.IDLE, []):
            elevator_list.append(elevator)
        elevator_list.sort(key=lambda e: abs(e.current_floor - floor))
        return elevator_list

    def _mark_elevator_busy(self, elevator):
        """Mark elevator as busy (must be called with state_lock held)"""
        elevator.status = State.MOVING
        self.state_to_elevators[State.IDLE].remove(elevator)
        self.state_to_elevators[State.MOVING].append(elevator)
        self.elevator_in_use += 1

    def _mark_elevator_idle(self, elevator):
        """Mark elevator as idle and notify waiting threads"""
        with self.elevator_available:
            elevator.status = State.IDLE
            self.state_to_elevators[State.MOVING].remove(elevator)
            self.state_to_elevators[State.IDLE].append(elevator)
            self.elevator_in_use -= 1
            
            # NOTIFY waiting request processor
            self.elevator_available.notify()
            print(f"✓ Elevator {elevator.id} is now IDLE. Notified request processor.")

    def _assign_request_to_elevator(self, elevator, request):
        """Send request to elevator's task queue"""
        task_queue = self.elevator_task_queues[elevator.id]
        task_queue.put(request)

    def _elevator_worker_loop(self, elevator_id):
        """
        Worker thread for each elevator.
        Processes tasks from its dedicated queue.
        """
        elevator = self.elevators[elevator_id]
        task_queue = self.elevator_task_queues[elevator_id]
        
        print(f"→ Elevator {elevator_id} Worker Loop started")
        
        while self.running:
            try:
                # Wait for a task
                request = task_queue.get(timeout=1.0)
                
                if request is None:  # Stop signal
                    break
                
                # Execute the request
                self._execute_elevator_request(elevator, request)
                
            except Empty:
                continue
            except Exception as e:
                print(f"✗ Error in elevator {elevator_id}: {e}")

    def _execute_elevator_request(self, elevator, request):
        """Execute a single elevator request"""
        print(f"\n→ Elevator {elevator.id} starting journey")
        
        # Move to pickup floor
        self._move_elevator(elevator, elevator.current_floor, request.current_floor)
        print(f"✓ Elevator {elevator.id} picked up passenger at floor {request.current_floor}")
        
        # Move to destination floor
        self._move_elevator(elevator, elevator.current_floor, request.destination_floor)
        print(f"✓ Elevator {elevator.id} dropped off passenger at floor {request.destination_floor}")
        
        # Mark as idle (will notify waiting request processor)
        self._mark_elevator_idle(elevator)

    def _move_elevator(self, elevator, start, destination):
        """Move elevator from start to destination floor"""
        if destination == start:
            print(f"  Elevator {elevator.id} already at floor {start}")
            return
        
        direction = "↑" if destination > start else "↓"
        
        if destination > start:
            for floor in range(start + 1, destination + 1):
                elevator.current_floor = floor
                time.sleep(0.3)  # Simulate movement time
                print(f"  {direction} Elevator {elevator.id} at floor {floor}")
        else:
            for floor in range(start - 1, destination - 1, -1):
                elevator.current_floor = floor
                time.sleep(0.3)
                print(f"  {direction} Elevator {elevator.id} at floor {floor}")
