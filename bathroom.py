"""
UNISEX BATHROOM SYNCHRONIZATION PROBLEM
========================================

PROBLEM STATEMENT:
Design a thread-safe unisex bathroom system with the following requirements:

CONSTRAINTS:
1. The bathroom has a maximum capacity of N people at a time
2. Only one gender can use the bathroom at any given time
   - Multiple men can be in the bathroom together (up to capacity)
   - Multiple women can be in the bathroom together (up to capacity)
   - Men and women CANNOT be in the bathroom at the same time
3. No starvation - if someone of the opposite gender is waiting,
   don't allow more people of the current gender to enter indefinitely

MULTIPLE SOLUTIONS PROVIDED BELOW:
- Solution 1: Condition Variable Only (Simple & Clean)
- Solution 2: Semaphore + Condition (Natural Capacity Limiting)
- Solution 3: Semaphore + Lock (Alternative Approach)
- Solution 4: With Anti-Starvation Mechanism
"""

import threading
import time
import random


# ========================================================================
# YOUR ORIGINAL CODE (COMMENTED OUT)
# ========================================================================
"""
ISSUES WITH YOUR ORIGINAL CODE:
1. Using Queue for counting - wrong tool (Queues are for data passing)
2. Holding semaphore during sleep - blocks parallel execution
3. male_condition and female_condition not defined
4. Mixing locks and conditions incorrectly

class Bathroom:
    def __init__(self, capacity=3):
        self.capacity = capacity
        self.female_queue = Queue(maxsize=capacity)
        self.male_queue = Queue(maxsize=capacity)

        self.lock = threading.Lock()
        self.male_semaphore = threading.Semaphore(self.capacity)
        self.female_semaphore = threading.Semaphore(self.capacity)


    def check_if_male_can_enter(self):
        with self.lock:
        return self.female_queue.qsize() == 0

    def release_male_thread_accordingly(self):
        with self.lock:
        if self.male_queue.qsize() == 0:
            self.female_condition.notify()
            return

        self.male_condition.notify()

    def check_if_female_can_enter(self):
        with self.lock:
        return self.male_queue.qsize() == 0

    def release_female_thread_accordingly(self):
        with self.lock:
        if self.female_queue.qsize() == 0:
            self.male_condition.notify()
            return

        self.female_condition.notify()

    def enter_male(self):
        self.male_semaphore.acquire()
            while not self.check_if_male_can_enter():
                print(f"{threading.current_thread().name} waiting to get into bathroom")
                self.male_condition.wait()
            print(f"{threading.current_thread().name} got into bathroom")
            self.male_queue.put(threading.current_thread().name)
            print(f"{threading.current_thread().name} Will be spending time: {random.randint(1, 3)} in bathroom")
            time.sleep(random.randint(1, 3))
            self.male_queue.get()
            print(f"{threading.current_thread().name} left bathroom")
        self.male_semaphore.release()
            self.release_male_thread_accordingly()

    def enter_female(self):
        with self.female_semaphore:
            while not self.check_if_female_can_enter():
                print(f"{threading.current_thread().name} waiting to get into bathroom")
                self.female_condition.wait()
            print(f"{threading.current_thread().name} got into bathroom")
            self.female_queue.put(threading.current_thread().name)
            print(f"{threading.current_thread().name} Will be spending time: {random.randint(1, 3)} in bathroom")
            time.sleep(random.randint(1, 3))
            self.female_queue.get()
            print(f"{threading.current_thread().name} left bathroom")
            self.release_female_thread_accordingly()
"""


# ========================================================================
# SOLUTION 1: CONDITION VARIABLE ONLY (SIMPLE & CLEAN)
# ========================================================================
# KEY CONCEPT: Use single Condition with counters
# - Lock only held during state checks/updates
# - Work (sleep) happens OUTSIDE lock for parallelism
# - notify_all() wakes all waiting threads
# ========================================================================
#
# class BathroomSolution1_ConditionOnly:
#     """
#     SIMPLEST SOLUTION: Single Condition Variable with counters
#
#     PROS:
#     - Clean and simple
#     - Easy to understand
#     - Minimal synchronization primitives
#
#     CONS:
#     - Must manually track capacity
#     - Easy to forget to release lock during work
#     """
#
#     def __init__(self, capacity=3):
#         self.capacity = capacity
#         self.lock = threading.Lock()
#         self.condition = threading.Condition(self.lock)
#
#         # Counters for current occupancy
#         self.males_inside = 0
#         self.females_inside = 0
#
#     def enter_male(self):
#         # STEP 1: Acquire lock, wait for valid conditions, update state
#         with self.condition:
#             # Wait while: females are inside OR capacity is full
#             while self.females_inside > 0 or self.males_inside >= self.capacity:
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (females={self.females_inside}, males={self.males_inside})")
#                 self.condition.wait()  # Releases lock and waits
#
#             # Safe to enter now
#             self.males_inside += 1
#             print(f"✅ [{threading.current_thread().name}] ENTERED bathroom (males={self.males_inside}, females={self.females_inside})")
#
#         # STEP 2: Do work OUTSIDE lock - THIS IS WHERE PARALLELISM HAPPENS!
#         # Multiple males can sleep here simultaneously!
#         time.sleep(random.uniform(0.5, 2.0))
#
#         # STEP 3: Re-acquire lock, update state, notify others
#         with self.condition:
#             self.males_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT bathroom (males={self.males_inside}, females={self.females_inside})")
#             self.condition.notify_all()  # Wake up ALL waiting threads
#
#     def enter_female(self):
#         with self.condition:
#             while self.males_inside > 0 or self.females_inside >= self.capacity:
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (males={self.males_inside}, females={self.females_inside})")
#                 self.condition.wait()
#
#             self.females_inside += 1
#             print(f"✅ [{threading.current_thread().name}] ENTERED bathroom (males={self.males_inside}, females={self.females_inside})")
#
#         # Parallel work outside lock
#         time.sleep(random.uniform(0.5, 2.0))
#
#         with self.condition:
#             self.females_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT bathroom (males={self.males_inside}, females={self.females_inside})")
#             self.condition.notify_all()
#
#
# # ========================================================================
# # SOLUTION 1B: OPTIMIZED NOTIFICATIONS (More Efficient)
# # ========================================================================
# # KEY IMPROVEMENT: Only notify threads when it actually makes sense
# # - Notify opposite gender ONLY when bathroom becomes empty
# # - Notify same gender ONLY when capacity opens up
# # ========================================================================
#
# class BathroomSolution1B_OptimizedNotifications:
#     """
#     OPTIMIZED VERSION: Selective notifications
#
#     IMPROVEMENTS:
#     - Only wakes opposite gender when bathroom is empty
#     - Only wakes same gender when space becomes available
#     - Reduces unnecessary context switches
#
#     This is what the user correctly identified!
#     """
#
#     def __init__(self, capacity=3):
#         self.capacity = capacity
#         self.lock = threading.Lock()
#         self.condition = threading.Condition(self.lock)
#
#         self.males_inside = 0
#         self.females_inside = 0
#
#         # Track waiting threads (for better notification decisions)
#         self.males_waiting = 0
#         self.females_waiting = 0
#
#     def enter_male(self):
#         with self.condition:
#             self.males_waiting += 1
#
#             while self.females_inside > 0 or self.males_inside >= self.capacity:
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (F={self.females_inside}, M={self.males_inside}, F_wait={self.females_waiting})")
#                 self.condition.wait()
#
#             self.males_waiting -= 1
#             self.males_inside += 1
#             print(f"✅ [{threading.current_thread().name}] ENTERED (M={self.males_inside}, F={self.females_inside})")
#
#         # Work outside lock
#         time.sleep(random.uniform(0.5, 2.0))
#
#         with self.condition:
#             self.males_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT (M={self.males_inside}, F={self.females_inside})")
#
#             # OPTIMIZATION: Smart notification strategy
#             if self.males_inside == 0:
#                 # Last male out - notify FEMALES if any are waiting
#                 if self.females_waiting > 0:
#                     print(f"   💡 [{threading.current_thread().name}] Bathroom empty - notifying females")
#                     self.condition.notify_all()
#             else:
#                 # Males still inside - only notify MORE MALES if there's space
#                 if self.males_waiting > 0 and self.males_inside < self.capacity:
#                     print(f"   💡 [{threading.current_thread().name}] Space available - notifying waiting males")
#                     self.condition.notify_all()
#
#     def enter_female(self):
#         with self.condition:
#             self.females_waiting += 1
#
#             while self.males_inside > 0 or self.females_inside >= self.capacity:
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (M={self.males_inside}, F={self.females_inside}, M_wait={self.males_waiting})")
#                 self.condition.wait()
#
#             self.females_waiting -= 1
#             self.females_inside += 1
#             print(f"✅ [{threading.current_thread().name}] ENTERED (M={self.males_inside}, F={self.females_inside})")
#
#         time.sleep(random.uniform(0.5, 2.0))
#
#         with self.condition:
#             self.females_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT (M={self.males_inside}, F={self.females_inside})")
#
#             # OPTIMIZATION: Smart notification strategy
#             if self.females_inside == 0:
#                 # Last female out - notify MALES if any are waiting
#                 if self.males_waiting > 0:
#                     print(f"   💡 [{threading.current_thread().name}] Bathroom empty - notifying males")
#                     self.condition.notify_all()
#             else:
#                 # Females still inside - only notify MORE FEMALES if there's space
#                 if self.females_waiting > 0 and self.females_inside < self.capacity:
#                     print(f"   💡 [{threading.current_thread().name}] Space available - notifying waiting females")
#                     self.condition.notify_all()
#
#
# # ========================================================================
# # SOLUTION 2: SEMAPHORE + CONDITION (HYBRID - BEST FOR CAPACITY LIMITS)
# # ========================================================================
# # KEY CONCEPT: Semaphore naturally handles capacity, Condition handles coordination
# # - Semaphore allows exactly N threads in parallel
# # - Condition coordinates male/female switching
# # ========================================================================
#
# class BathroomSolution2_SemaphoreAndCondition:
#     """
#     HYBRID SOLUTION: Semaphore for capacity + Condition for coordination
#
#     PROS:
#     - Semaphore naturally limits parallelism (cleaner)
#     - Condition handles male/female logic
#     - Capacity enforcement is automatic
#
#     CONS:
#     - More synchronization primitives
#     - Slightly more complex
#     """
#
#     def __init__(self, capacity=3):
#         self.capacity = capacity
#
#         # Separate semaphores for each gender
#         self.male_semaphore = threading.Semaphore(capacity)
#         self.female_semaphore = threading.Semaphore(capacity)
#
#         # Condition for coordinating gender switching
#         self.lock = threading.Lock()
#         self.condition = threading.Condition(self.lock)
#
#         # Track occupancy
#         self.males_inside = 0
#         self.females_inside = 0
#
#     def enter_male(self):
#         # STEP 1: Check if males can enter (wait for females to leave)
#         with self.condition:
#             while self.females_inside > 0:
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING for females to leave (females={self.females_inside})")
#                 self.condition.wait()
#             self.males_inside += 1
#
#         # STEP 2: Acquire semaphore (rate limiting - allows N males in parallel)
#         self.male_semaphore.acquire()
#         print(f"✅ [{threading.current_thread().name}] ENTERED bathroom (males={self.males_inside})")
#
#         # STEP 3: Parallel work - up to 'capacity' males execute here!
#         time.sleep(random.uniform(0.5, 2.0))
#
#         # STEP 4: Release semaphore and update state
#         self.male_semaphore.release()
#         with self.condition:
#             self.males_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT bathroom (males={self.males_inside})")
#             if self.males_inside == 0:
#                 # Last male out - notify females
#                 self.condition.notify_all()
#
#     def enter_female(self):
#         with self.condition:
#             while self.males_inside > 0:
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING for males to leave (males={self.males_inside})")
#                 self.condition.wait()
#             self.females_inside += 1
#
#         self.female_semaphore.acquire()
#         print(f"✅ [{threading.current_thread().name}] ENTERED bathroom (females={self.females_inside})")
#
#         time.sleep(random.uniform(0.5, 2.0))
#
#         self.female_semaphore.release()
#         with self.condition:
#             self.females_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT bathroom (females={self.females_inside})")
#             if self.females_inside == 0:
#                 self.condition.notify_all()
#
#
# # ========================================================================
# # SOLUTION 3: SEMAPHORE + LOCK (ALTERNATIVE - SIMPLER STATE)
# # ========================================================================
# # KEY CONCEPT: Single semaphore + lock to track current gender
# # - One semaphore controls total capacity
# # - Lock protects gender state
# # ========================================================================
#
# class BathroomSolution3_SemaphoreAndLock:
#     """
#     ALTERNATIVE SOLUTION: Single Semaphore + Lock
#
#     PROS:
#     - Single semaphore (simpler than two)
#     - Clear gender state tracking
#
#     CONS:
#     - Busy waiting or needs condition anyway
#     - Not as clean as other solutions
#     """
#
#     def __init__(self, capacity=3):
#         self.capacity = capacity
#         self.semaphore = threading.Semaphore(capacity)
#
#         self.lock = threading.Lock()
#         self.condition = threading.Condition(self.lock)
#
#         self.current_gender = None  # None, 'M', or 'F'
#         self.count = 0
#
#     def enter_male(self):
#         with self.condition:
#             # Wait while females are in bathroom
#             while self.current_gender == 'F':
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (current gender: {self.current_gender})")
#                 self.condition.wait()
#
#             # Set gender if bathroom is empty
#             if self.current_gender is None:
#                 self.current_gender = 'M'
#
#             self.count += 1
#
#         # Acquire semaphore (capacity control)
#         self.semaphore.acquire()
#         print(f"✅ [{threading.current_thread().name}] ENTERED bathroom (gender={self.current_gender}, count={self.count})")
#
#         # Parallel work
#         time.sleep(random.uniform(0.5, 2.0))
#
#         # Release and cleanup
#         self.semaphore.release()
#         with self.condition:
#             self.count -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT bathroom (count={self.count})")
#
#             # If last person, reset gender
#             if self.count == 0:
#                 self.current_gender = None
#                 self.condition.notify_all()
#
#     def enter_female(self):
#         with self.condition:
#             while self.current_gender == 'M':
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (current gender: {self.current_gender})")
#                 self.condition.wait()
#
#             if self.current_gender is None:
#                 self.current_gender = 'F'
#
#             self.count += 1
#
#         self.semaphore.acquire()
#         print(f"✅ [{threading.current_thread().name}] ENTERED bathroom (gender={self.current_gender}, count={self.count})")
#
#         time.sleep(random.uniform(0.5, 2.0))
#
#         self.semaphore.release()
#         with self.condition:
#             self.count -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT bathroom (count={self.count})")
#
#             if self.count == 0:
#                 self.current_gender = None
#                 self.condition.notify_all()
#
#
# # ========================================================================
# # SOLUTION 4: WITH ANTI-STARVATION MECHANISM
# # ========================================================================
# # KEY CONCEPT: Prevent one gender from monopolizing bathroom
# # - Track waiting counts for each gender
# # - Force gender switch after threshold
# # ========================================================================
#
# class BathroomSolution4_AntiStarvation:
#     """
#     ADVANCED SOLUTION: With Anti-Starvation
#
#     PROS:
#     - Prevents one gender from monopolizing bathroom
#     - Fair access to both genders
#
#     CONS:
#     - More complex logic
#     - Need to tune starvation threshold
#     """
#
#     def __init__(self, capacity=3, max_consecutive=5):
#         self.capacity = capacity
#         self.max_consecutive = max_consecutive  # Max same-gender entries before forced switch
#
#         self.lock = threading.Lock()
#         self.condition = threading.Condition(self.lock)
#
#         # Occupancy tracking
#         self.males_inside = 0
#         self.females_inside = 0
#
#         # Waiting tracking (for anti-starvation)
#         self.males_waiting = 0
#         self.females_waiting = 0
#
#         # Consecutive entry counter
#         self.consecutive_males = 0
#         self.consecutive_females = 0
#
#     def enter_male(self):
#         with self.condition:
#             self.males_waiting += 1
#
#             # Wait while:
#             # 1. Females are inside, OR
#             # 2. Capacity is full, OR
#             # 3. Females are waiting AND males have used bathroom too much (anti-starvation)
#             while (self.females_inside > 0 or
#                    self.males_inside >= self.capacity or
#                    (self.females_waiting > 0 and self.consecutive_males >= self.max_consecutive)):
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (M={self.males_inside}, F={self.females_inside}, "
#                       f"M_wait={self.males_waiting}, F_wait={self.females_waiting}, consec_M={self.consecutive_males})")
#                 self.condition.wait()
#
#             # Safe to enter
#             self.males_waiting -= 1
#             self.males_inside += 1
#             self.consecutive_males += 1
#             self.consecutive_females = 0  # Reset female counter
#             print(f"✅ [{threading.current_thread().name}] ENTERED (M={self.males_inside}, F={self.females_inside}, consec_M={self.consecutive_males})")
#
#         # Parallel work
#         time.sleep(random.uniform(0.5, 2.0))
#
#         with self.condition:
#             self.males_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT (M={self.males_inside}, F={self.females_inside})")
#             self.condition.notify_all()
#
#     def enter_female(self):
#         with self.condition:
#             self.females_waiting += 1
#
#             while (self.males_inside > 0 or
#                    self.females_inside >= self.capacity or
#                    (self.males_waiting > 0 and self.consecutive_females >= self.max_consecutive)):
#                 print(f"  [{threading.current_thread().name}] 🚫 WAITING (M={self.males_inside}, F={self.females_inside}, "
#                       f"M_wait={self.males_waiting}, F_wait={self.females_waiting}, consec_F={self.consecutive_females})")
#                 self.condition.wait()
#
#             self.females_waiting -= 1
#             self.females_inside += 1
#             self.consecutive_females += 1
#             self.consecutive_males = 0
#             print(f"✅ [{threading.current_thread().name}] ENTERED (M={self.males_inside}, F={self.females_inside}, consec_F={self.consecutive_females})")
#
#         time.sleep(random.uniform(0.5, 2.0))
#
#         with self.condition:
#             self.females_inside -= 1
#             print(f"🚪 [{threading.current_thread().name}] LEFT (M={self.males_inside}, F={self.females_inside})")
#             self.condition.notify_all()
#
#
# # ========================================================================
# # TEST FUNCTIONS
# # ========================================================================
#
# def test_solution(BathroomClass, solution_name, num_males=6, num_females=6):
#     """Test any bathroom solution"""
#     print("\n" + "="*80)
#     print(f"TESTING: {solution_name}")
#     print("="*80 + "\n")
#
#     bathroom = BathroomClass(capacity=3)
#     threads = []
#
#     # Create male threads
#     for i in range(num_males):
#         t = threading.Thread(name=f"Male-{i:02d}", target=bathroom.enter_male)
#         threads.append(t)
#
#     # Create female threads
#     for i in range(num_females):
#         t = threading.Thread(name=f"Female-{i:02d}", target=bathroom.enter_female)
#         threads.append(t)
#
#     # Shuffle for randomness
#     random.shuffle(threads)
#
#     # Start all threads
#     for t in threads:
#         t.start()
#         time.sleep(random.uniform(0.05, 0.2))  # Stagger starts slightly
#
#     # Wait for all to complete
#     for t in threads:
#         t.join()
#
#     print(f"\n{'='*80}")
#     print(f"COMPLETED: {solution_name}")
#     print(f"{'='*80}\n")
#
#
# # ========================================================================
# # MAIN - RUN ALL TESTS
# # ========================================================================
#
# if __name__ == "__main__":
#     print("""
#     ╔══════════════════════════════════════════════════════════════════╗
#     ║         UNISEX BATHROOM - ALL SOLUTIONS DEMONSTRATION            ║
#     ╚══════════════════════════════════════════════════════════════════╝
#
#     This demonstrates 4 different approaches to solving the bathroom problem.
#     Watch how multiple threads of the same gender execute in PARALLEL!
#     """)
#
#     # Test all solutions
#     test_solution(BathroomSolution1_ConditionOnly, "Solution 1: Condition Variable Only (Simple)")
#     time.sleep(2)
#
#     test_solution(BathroomSolution1B_OptimizedNotifications, "Solution 1B: Optimized Notifications (Smart!)")
#     time.sleep(2)
#
#     test_solution(BathroomSolution2_SemaphoreAndCondition, "Solution 2: Semaphore + Condition")
#     time.sleep(2)
#
#     test_solution(BathroomSolution3_SemaphoreAndLock, "Solution 3: Semaphore + Lock")
#     time.sleep(2)
#
#     test_solution(BathroomSolution4_AntiStarvation, "Solution 4: With Anti-Starvation", num_males=8, num_females=8)
#
#     print("""
#     ╔══════════════════════════════════════════════════════════════════╗
#     ║                    ALL TESTS COMPLETED!                          ║
#     ╠══════════════════════════════════════════════════════════════════╣
#     ║  KEY OBSERVATIONS:                                               ║
#     ║  1. Multiple threads of same gender execute IN PARALLEL          ║
#     ║  2. Threads hold locks ONLY during state checks/updates          ║
#     ║  3. Work (time.sleep) happens OUTSIDE locks                      ║
#     ║  4. notify_all() ensures all waiting threads get woken up        ║
#     ╚══════════════════════════════════════════════════════════════════╝
#     """)

class Bathroom:
    def __init__(self, capacity=3):
        self.mutex = threading.Lock()
        self.male_condition = threading.Condition(self.mutex)
        self.female_condition = threading.Condition(self.mutex)

        self.male_inside = 0
        self.female_inside = 0
        self.capacity = capacity

    def enter_male(self):
        with self.male_condition:
            while self.female_inside != 0 or self.male_inside==self.capacity:
                print(f"{threading.current_thread().name} waiting for the bathroom Female: {self.female_inside}, Male: {self.male_inside}")
                self.male_condition.wait()
        self.male_inside += 1
        print(f"{threading.current_thread().name} entered inside of the bathroom Current Status: Female: {self.female_inside}, Male: {self.male_inside}")

        time.sleep(random.randint(1, 3))

        self.male_inside -= 1
        print(f"{threading.current_thread().name} left the bathroom")

        with self.male_condition:
            if self.male_inside == 0:
                self.female_condition.notify_all()

    def enter_female(self):
        with self.female_condition:
            while self.male_inside != 0 or self.female_inside == self.capacity:
                print(f"{threading.current_thread().name} waiting for the bathroom Female: {self.female_inside}, Male: {self.male_inside}")
                self.female_condition.wait()
        self.female_inside += 1
        print(f"{threading.current_thread().name} entered inside of the bathroom Current Status: Female: {self.female_inside}, Male: {self.male_inside}")

        time.sleep(random.randint(1, 3))

        self.female_inside -= 1
        print(f"{threading.current_thread().name} left the bathroom")

        with self.female_condition:
            if self.female_inside == 0:
                self.male_condition.notify_all()


print("\n" + "="*80)


bathroom = Bathroom(capacity=3)
threads = []

# Create male threads
for i in range(5):
    t = threading.Thread(name=f"Male-{i:02d}", target=bathroom.enter_male)
    threads.append(t)

# Create female threads
for i in range(5):
    t = threading.Thread(name=f"Female-{i:02d}", target=bathroom.enter_female)
    threads.append(t)

# Shuffle for randomness
random.shuffle(threads)

# Start all threads
for t in threads:
    t.start()
    time.sleep(random.uniform(0.05, 0.2))  # Stagger starts slightly

# Wait for all to complete
for t in threads:
    t.join()


class