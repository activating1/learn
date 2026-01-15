"""
BATHROOM PROBLEM - QUEUE-BASED IMPLEMENTATIONS
==============================================

Demonstrating different ways to solve the bathroom problem using Queue
"""

import threading
import time
import random
from queue import Queue, Empty


# ========================================================================
# APPROACH 1: Queue as Token Bucket (Semaphore-like)
# ========================================================================

class BathroomQueueTokens:
    """
    Use Queue to hold 'tokens' representing bathroom capacity
    
    CONCEPT:
    - Queue contains N tokens (one per capacity slot)
    - Thread gets token to enter, returns token when leaving
    - Still need Lock/Condition for gender coordination
    """
    
    def __init__(self, capacity=3):
        self.capacity = capacity
        
        # Token queue - starts with N tokens
        self.tokens = Queue(maxsize=capacity)
        for i in range(capacity):
            self.tokens.put(f"token-{i}")  # Put tokens in queue
        
        # Gender coordination
        self.lock = threading.Lock()
        self.condition = threading.Condition(self.lock)
        self.males_inside = 0
        self.females_inside = 0
        
    def enter_male(self):
        thread_name = threading.current_thread().name
        
        # Step 1: Wait for permission (gender check)
        with self.condition:
            while self.females_inside > 0:
                print(f"  [{thread_name}] 🚫 Waiting (females inside)")
                self.condition.wait()
            self.males_inside += 1
        
        # Step 2: Get token from queue (capacity control)
        print(f"  [{thread_name}] 🎫 Trying to get token...")
        token = self.tokens.get()  # Blocks if no tokens available
        print(f"✅ [{thread_name}] ENTERED with {token} (M={self.males_inside})")
        
        # Step 3: Use bathroom
        time.sleep(random.uniform(0.5, 1.5))
        
        # Step 4: Return token and update state
        self.tokens.put(token)  # Return token to queue
        with self.condition:
            self.males_inside -= 1
            print(f"🚪 [{thread_name}] LEFT, returned {token} (M={self.males_inside})")
            if self.males_inside == 0:
                self.condition.notify_all()
    
    def enter_female(self):
        thread_name = threading.current_thread().name
        
        with self.condition:
            while self.males_inside > 0:
                print(f"  [{thread_name}] 🚫 Waiting (males inside)")
                self.condition.wait()
            self.females_inside += 1
        
        print(f"  [{thread_name}] 🎫 Trying to get token...")
        token = self.tokens.get()
        print(f"✅ [{thread_name}] ENTERED with {token} (F={self.females_inside})")
        
        time.sleep(random.uniform(0.5, 1.5))
        
        self.tokens.put(token)
        with self.condition:
            self.females_inside -= 1
            print(f"🚪 [{thread_name}] LEFT, returned {token} (F={self.females_inside})")
            if self.females_inside == 0:
                self.condition.notify_all()


# ========================================================================
# APPROACH 2: Queue for Ordering Requests (Fairness)
# ========================================================================

class BathroomQueueFairness:
    """
    Use Queues to order incoming requests for fairness
    
    CONCEPT:
    - Separate queues for male/female requests
    - Process requests in order from appropriate queue
    - Good for preventing starvation
    """
    
    def __init__(self, capacity=3):
        self.capacity = capacity
        
        # Request queues - threads put themselves here
        self.male_requests = Queue()
        self.female_requests = Queue()
        
        # Synchronization
        self.lock = threading.Lock()
        self.males_inside = 0
        self.females_inside = 0
        
        # Events for individual threads
        self.thread_events = {}
        
    def enter_male(self):
        thread_name = threading.current_thread().name
        
        # Create event for this thread
        my_event = threading.Event()
        self.thread_events[thread_name] = my_event
        
        # Put request in queue
        print(f"  [{thread_name}] 📝 Joining male queue")
        self.male_requests.put(thread_name)
        
        # Wait for permission
        print(f"  [{thread_name}] ⏳ Waiting for my turn...")
        self._process_male_queue()
        my_event.wait()  # Wait until granted permission
        
        print(f"✅ [{thread_name}] ENTERED (M={self.males_inside})")
        
        # Use bathroom
        time.sleep(random.uniform(0.5, 1.5))
        
        # Leave
        with self.lock:
            self.males_inside -= 1
            print(f"🚪 [{thread_name}] LEFT (M={self.males_inside})")
            
            # Try to let more males in OR switch to females
            self._process_male_queue()
            if self.males_inside == 0 and not self.male_requests.empty():
                self._process_male_queue()
            elif self.males_inside == 0:
                self._process_female_queue()
    
    def _process_male_queue(self):
        """Check if we can let next male in"""
        with self.lock:
            # Can enter if: no females inside AND capacity available
            if (self.females_inside == 0 and 
                self.males_inside < self.capacity and 
                not self.male_requests.empty()):
                
                try:
                    next_male = self.male_requests.get_nowait()
                    self.males_inside += 1
                    print(f"   💡 Granting permission to {next_male}")
                    self.thread_events[next_male].set()
                except Empty:
                    pass
    
    def enter_female(self):
        thread_name = threading.current_thread().name
        
        my_event = threading.Event()
        self.thread_events[thread_name] = my_event
        
        print(f"  [{thread_name}] 📝 Joining female queue")
        self.female_requests.put(thread_name)
        
        print(f"  [{thread_name}] ⏳ Waiting for my turn...")
        self._process_female_queue()
        my_event.wait()
        
        print(f"✅ [{thread_name}] ENTERED (F={self.females_inside})")
        
        time.sleep(random.uniform(0.5, 1.5))
        
        with self.lock:
            self.females_inside -= 1
            print(f"🚪 [{thread_name}] LEFT (F={self.females_inside})")
            
            self._process_female_queue()
            if self.females_inside == 0 and not self.female_requests.empty():
                self._process_female_queue()
            elif self.females_inside == 0:
                self._process_male_queue()
    
    def _process_female_queue(self):
        """Check if we can let next female in"""
        with self.lock:
            if (self.males_inside == 0 and 
                self.females_inside < self.capacity and 
                not self.female_requests.empty()):
                
                try:
                    next_female = self.female_requests.get_nowait()
                    self.females_inside += 1
                    print(f"   💡 Granting permission to {next_female}")
                    self.thread_events[next_female].set()
                except Empty:
                    pass


# ========================================================================
# APPROACH 3: Pure Queue (Closest to Your Original Attempt)
# ========================================================================

class BathroomPureQueue:
    """
    Use Queue.qsize() to track occupancy (what you tried originally)
    
    CONCEPT:
    - Queue items represent people inside
    - Use qsize() to check occupancy
    - Requires careful synchronization
    """
    
    def __init__(self, capacity=3):
        self.capacity = capacity
        
        # Queues to track who's inside
        self.males_queue = Queue()
        self.females_queue = Queue()
        
        # Lock for coordination
        self.lock = threading.Lock()
        self.condition = threading.Condition(self.lock)
        
    def enter_male(self):
        thread_name = threading.current_thread().name
        
        with self.condition:
            # Wait while: females inside OR capacity full
            while self.females_queue.qsize() > 0 or self.males_queue.qsize() >= self.capacity:
                print(f"  [{thread_name}] 🚫 Waiting (F={self.females_queue.qsize()}, M={self.males_queue.qsize()})")
                self.condition.wait()
            
            # Enter - put marker in queue
            self.males_queue.put(thread_name)
            print(f"✅ [{thread_name}] ENTERED (M={self.males_queue.qsize()})")
        
        # Use bathroom (outside lock!)
        time.sleep(random.uniform(0.5, 1.5))
        
        with self.condition:
            # Leave - remove marker from queue
            try:
                self.males_queue.get_nowait()
                print(f"🚪 [{thread_name}] LEFT (M={self.males_queue.qsize()})")
                self.condition.notify_all()
            except Empty:
                pass
    
    def enter_female(self):
        thread_name = threading.current_thread().name
        
        with self.condition:
            while self.males_queue.qsize() > 0 or self.females_queue.qsize() >= self.capacity:
                print(f"  [{thread_name}] 🚫 Waiting (M={self.males_queue.qsize()}, F={self.females_queue.qsize()})")
                self.condition.wait()
            
            self.females_queue.put(thread_name)
            print(f"✅ [{thread_name}] ENTERED (F={self.females_queue.qsize()})")
        
        time.sleep(random.uniform(0.5, 1.5))
        
        with self.condition:
            try:
                self.females_queue.get_nowait()
                print(f"🚪 [{thread_name}] LEFT (F={self.females_queue.qsize()})")
                self.condition.notify_all()
            except Empty:
                pass


# ========================================================================
# TESTS
# ========================================================================

def test_solution(BathroomClass, name):
    print("\n" + "="*80)
    print(f"TESTING: {name}")
    print("="*80 + "\n")
    
    bathroom = BathroomClass(capacity=3)
    threads = []
    
    # Create threads
    for i in range(4):
        t = threading.Thread(name=f"Male-{i}", target=bathroom.enter_male)
        threads.append(t)
    
    for i in range(4):
        t = threading.Thread(name=f"Female-{i}", target=bathroom.enter_female)
        threads.append(t)
    
    # Shuffle and start
    random.shuffle(threads)
    for t in threads:
        t.start()
        time.sleep(random.uniform(0.05, 0.15))
    
    # Wait for completion
    for t in threads:
        t.join()
    
    print(f"\n{'='*80}")
    print(f"COMPLETED: {name}")
    print("="*80)


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║           BATHROOM PROBLEM - QUEUE-BASED SOLUTIONS              ║
    ╚══════════════════════════════════════════════════════════════════╝
    
    Three different approaches using Python's Queue:
    1. Queue as Token Bucket (semaphore-like)
    2. Queue for Request Ordering (fairness)
    3. Pure Queue with qsize() (your original attempt, improved)
    """)
    
    test_solution(BathroomQueueTokens, "Approach 1: Queue as Token Bucket")
    time.sleep(1)
    
    test_solution(BathroomQueueFairness, "Approach 2: Queue for Request Ordering")
    time.sleep(1)
    
    test_solution(BathroomPureQueue, "Approach 3: Pure Queue (qsize)")
    
    print("""
    
    ╔══════════════════════════════════════════════════════════════════╗
    ║                       QUEUE APPROACHES - SUMMARY                 ║
    ╠══════════════════════════════════════════════════════════════════╣
    ║                                                                  ║
    ║  Approach 1 (Token Bucket):                                     ║
    ║    ✅ Queue naturally handles capacity limiting                  ║
    ║    ✅ Clean separation of concerns                               ║
    ║    ❌ Still needs Condition for gender coordination              ║
    ║                                                                  ║
    ║  Approach 2 (Request Ordering):                                 ║
    ║    ✅ Good for fairness (FIFO per gender)                        ║
    ║    ✅ Prevents starvation naturally                              ║
    ║    ❌ More complex with Events                                   ║
    ║                                                                  ║
    ║  Approach 3 (Pure Queue):                                       ║
    ║    ✅ Closest to your original attempt                           ║
    ║    ✅ Uses Queue.qsize() to track occupancy                      ║
    ║    ❌ Still needs Condition/Lock for coordination                ║
    ║                                                                  ║
    ║  VERDICT: Queue CAN be used, but Condition/Semaphore are        ║
    ║           usually cleaner for this problem!                     ║
    ║                                                                  ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)



