# Elevator System - Multi-threaded Architecture

## Problem Statement

**Challenge**: How to properly synchronize request processing when all elevators are busy?

### The Broken Approach ❌

```python
# THIS DOESN'T WORK!
def process_requests(self):
    # Check if all elevators busy
    if self.elevator_in_use == self.total_elevator:
        # How do we wait here? Just busy-waiting wastes CPU!
        pass
    
    # Get a free elevator
    elevator = self.get_free_elevator()
    
    # Use per-elevator lock
    with self.elevator_locks[elevator.id]:
        self.elevator_in_use += 1  # ⚠️ RACE CONDITION!
        # ... move elevator ...
        self.elevator_in_use -= 1  # ⚠️ RACE CONDITION!
```

**Problems:**
1. **No blocking mechanism** - Can't efficiently wait for an elevator
2. **Race condition** - Global counter modified inside per-elevator lock
3. **Check-then-act bug** - Between checking and acting, state can change
4. **No notification** - When elevator becomes free, how does waiter know?

---

## Solution: 3 Working Approaches

### Approach 1: Condition Variable (RECOMMENDED) ✅

**What we implemented above**

```python
# Synchronization primitives
self.state_lock = threading.Lock()
self.elevator_available = threading.Condition(self.state_lock)

# Request processor WAITS
def _wait_for_available_elevator(self, request_floor):
    with self.elevator_available:
        while self.running:
            free_elevators = self._get_free_elevators_near_floor(request_floor)
            
            if free_elevators:
                elevator = free_elevators[0]
                self._mark_elevator_busy(elevator)  # Protected by lock!
                return elevator
            
            # BLOCK here until notified
            self.elevator_available.wait()  # ⏳ WAITS
    
    return None

# Elevator worker NOTIFIES
def _mark_elevator_idle(self, elevator):
    with self.elevator_available:
        elevator.status = State.IDLE
        # ... update state ...
        self.elevator_in_use -= 1
        
        # Wake up waiting request processor
        self.elevator_available.notify()  # 🔔 NOTIFIES
```

**Why it works:**
- ✅ Single lock protects ALL shared state
- ✅ Atomic check-and-modify (no race condition)
- ✅ Efficient blocking (no busy-waiting)
- ✅ Automatic notification when elevator becomes free

---

### Approach 2: Semaphore 🔢

Alternative implementation using semaphore to track available elevators.

```python
class ElevatorServiceWithSemaphore:
    def __init__(self):
        self.elevators = {}
        self.available_elevators = threading.Semaphore(0)  # Start with 0
        self.state_lock = threading.Lock()
        # ... other init ...
    
    def register_elevator(self, elevator):
        with self.state_lock:
            self.elevators[elevator.id] = elevator
            # ... register ...
        
        # Increase semaphore count (one more elevator available)
        self.available_elevators.release()
    
    def _wait_for_available_elevator(self, request_floor):
        # BLOCK until semaphore > 0 (elevator available)
        self.available_elevators.acquire()  # ⏳ WAITS
        
        # Now we "own" an elevator slot, find which one
        with self.state_lock:
            free_elevators = self._get_free_elevators_near_floor(request_floor)
            if free_elevators:
                elevator = free_elevators[0]
                self._mark_elevator_busy(elevator)
                return elevator
            
            # Shouldn't happen, but handle edge case
            self.available_elevators.release()
            return None
    
    def _mark_elevator_idle(self, elevator):
        with self.state_lock:
            elevator.status = State.IDLE
            # ... update state ...
        
        # Release semaphore (elevator now available)
        self.available_elevators.release()  # 🔔 NOTIFIES
```

**Pros:**
- ✅ Clean counting semantics
- ✅ Built-in blocking/notification

**Cons:**
- ⚠️ Semaphore count and actual free elevators can desync
- ⚠️ Need careful handling of edge cases

---

### Approach 3: Blocking Queue of Available Elevators 📦

Use a queue to track which specific elevators are available.

```python
class ElevatorServiceWithQueue:
    def __init__(self):
        self.elevators = {}
        self.available_elevator_queue = Queue()  # Queue of elevator IDs
        self.elevator_locks = {}
        # ... other init ...
    
    def register_elevator(self, elevator):
        self.elevators[elevator.id] = elevator
        self.elevator_locks[elevator.id] = threading.Lock()
        
        # Put elevator in available queue
        self.available_elevator_queue.put(elevator.id)
    
    def _wait_for_available_elevator(self, request_floor):
        # Get next available elevator (BLOCKS if empty)
        elevator_id = self.available_elevator_queue.get()  # ⏳ WAITS
        
        elevator = self.elevators[elevator_id]
        
        with self.elevator_locks[elevator_id]:
            elevator.status = State.MOVING
        
        return elevator
    
    def _mark_elevator_idle(self, elevator):
        with self.elevator_locks[elevator.id]:
            elevator.status = State.IDLE
        
        # Put back in available queue
        self.available_elevator_queue.put(elevator.id)  # 🔔 NOTIFIES
```

**Pros:**
- ✅ Simple and intuitive
- ✅ Built-in FIFO ordering

**Cons:**
- ⚠️ Can't easily prioritize "nearest" elevator
- ⚠️ Less flexible for optimization algorithms

---

## Architecture Overview

### Thread Structure

```
┌─────────────────────────────────────────────────────────┐
│                    Main Thread                          │
│  - Initializes service                                  │
│  - Registers elevators                                  │
│  - Submits requests (via ThreadPoolExecutor)            │
└─────────────────┬───────────────────────────────────────┘
                  │
                  │ spawns
                  │
        ┌─────────┴─────────┬──────────────┬──────────────┐
        │                   │              │              │
        ▼                   ▼              ▼              ▼
┌───────────────┐  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│   Request     │  │  Elevator 1  │ │  Elevator 2  │ │  Elevator N  │
│  Processor    │  │    Worker    │ │    Worker    │ │    Worker    │
│    Thread     │  │    Thread    │ │    Thread    │ │    Thread    │
└───────────────┘  └──────────────┘ └──────────────┘ └──────────────┘
        │                   │              │              │
        │                   │              │              │
        ▼                   ▼              ▼              ▼
┌───────────────┐  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│  Request      │  │  Task Queue  │ │  Task Queue  │ │  Task Queue  │
│  Queue (Q)    │  │   Elevator1  │ │   Elevator2  │ │   ElevatorN  │
└───────────────┘  └──────────────┘ └──────────────┘ └──────────────┘
```

### Data Flow

1. **Request Submission** (Main/External threads)
   ```
   add_request(req) → request_queue.put(req)
   ```

2. **Request Processing** (Request Processor thread)
   ```
   request_queue.get() → wait_for_available_elevator() → assign_to_elevator()
   ```

3. **Elevator Execution** (Elevator Worker threads)
   ```
   task_queue.get() → execute_request() → mark_idle() → notify()
   ```

### Synchronization Points

| Operation | Lock/Sync | Why |
|-----------|-----------|-----|
| `add_request()` | Queue (built-in lock) | Thread-safe enqueue |
| `_wait_for_available_elevator()` | Condition Variable | Wait/notify for availability |
| `_mark_elevator_busy()` | state_lock | Atomic state update |
| `_mark_elevator_idle()` | Condition Variable | Atomic state update + notify |
| `_assign_request_to_elevator()` | Queue (built-in lock) | Thread-safe enqueue |

---

## Key Design Decisions

### 1. Why Condition Variable over Semaphore?

**Condition Variable wins because:**
- More flexible - can check complex conditions
- Natural with state machine (IDLE/MOVING)
- Easier to implement "nearest elevator" logic
- All state protected by single lock = less complexity

### 2. Why Per-Elevator Task Queues?

Each elevator has its own task queue instead of global dispatch:

```python
# Per-elevator queues
self.elevator_task_queues[elevator.id].put(request)
```

**Benefits:**
- Elevator threads don't compete for global queue
- Natural isolation (each elevator independent)
- Easy to implement elevator-specific optimizations later

### 3. Why Separate Request Processor Thread?

Could have done:
```python
# Bad: Process immediately in caller thread
def add_request(self, request):
    self.process_immediately(request)  # ❌ Blocks caller!
```

**Our approach:**
```python
# Good: Queue and return immediately
def add_request(self, request):
    self.request_queue.put(request)  # ✅ Non-blocking!
```

**Benefits:**
- Caller (external thread) doesn't block
- Centralized scheduling logic
- Can batch/optimize requests

---

## Common Pitfalls & Solutions

### Pitfall 1: Forgetting to Notify

```python
# BAD ❌
def _mark_elevator_idle(self, elevator):
    with self.state_lock:
        elevator.status = State.IDLE
        self.elevator_in_use -= 1
    # Forgot to notify! Request processor will wait forever!
```

```python
# GOOD ✅
def _mark_elevator_idle(self, elevator):
    with self.elevator_available:  # Use Condition, not plain Lock!
        elevator.status = State.IDLE
        self.elevator_in_use -= 1
        self.elevator_available.notify()  # Wake up waiter!
```

### Pitfall 2: Lock Ordering Deadlock

```python
# BAD ❌ - Can deadlock
Thread A: lock1 → lock2
Thread B: lock2 → lock1
```

**Our solution:** Use single global lock for all shared state
```python
# GOOD ✅ - Single lock
self.state_lock = threading.Lock()
self.elevator_available = threading.Condition(self.state_lock)
```

### Pitfall 3: Lost Wake-ups

```python
# BAD ❌ - Wake-up can be lost
if no_free_elevators:
    self.elevator_available.wait()  # What if notify() happened before?
```

```python
# GOOD ✅ - Check condition in loop
while self.running:
    if free_elevators:
        return free_elevators[0]
    self.elevator_available.wait()  # Safe: condition checked in loop
```

---

## Performance Considerations

### Time Complexity

| Operation | Complexity | Notes |
|-----------|-----------|-------|
| `add_request()` | O(1) | Queue append |
| `_wait_for_available_elevator()` | O(n log n) | Sorting elevators by distance |
| `_assign_request_to_elevator()` | O(1) | Queue append |
| `_execute_elevator_request()` | O(floors) | Movement simulation |

### Optimization Opportunities

1. **Pre-sorted elevator structures**
   - Use heap or tree for nearest-elevator lookup
   - Trade memory for O(log n) lookup

2. **Request batching**
   - Process multiple requests together
   - Optimize routes for multiple pickups

3. **Predictive positioning**
   - Move idle elevators to likely call floors
   - Learn patterns (morning rush, etc.)

---

## Testing Strategy

### Unit Tests
```python
def test_wait_when_all_busy():
    service = ElevatorService()
    # Register 2 elevators
    # Make both busy
    # Submit request - should wait
    # Free one elevator - should proceed
    pass

def test_concurrent_requests():
    service = ElevatorService()
    # Submit many requests concurrently
    # Verify: no lost requests, no duplicate assignments
    pass
```

### Stress Tests
```python
def test_many_elevators_many_requests():
    service = ElevatorService()
    # 100 elevators, 1000 requests
    # Should complete without deadlock/crash
    pass
```

### Race Condition Tests
```python
def test_race_condition_free_elevator():
    # Two threads try to grab same elevator
    # Should be atomic - only one succeeds
    pass
```

---

## Summary

**What we built:**
- ✅ 1 Request Processor thread (assigns requests)
- ✅ N Elevator Worker threads (execute independently)
- ✅ Condition Variable for wait/notify
- ✅ Thread-safe state management
- ✅ Proper blocking when all elevators busy
- ✅ Efficient notification when elevator becomes available

**Key insight:** The problem was synchronizing **resource availability** across threads. We solved it using a Condition Variable that:
1. Atomically checks state and waits if needed
2. Gets notified when state changes
3. Protects all shared state with single lock

This is a classic pattern applicable to many problems (thread pools, connection pools, etc.)!

