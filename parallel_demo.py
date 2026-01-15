"""
PROOF: Multiple threads execute in parallel with Condition variable
This demonstrates that lock is ONLY held during state checks
"""

import threading
import time
from datetime import datetime


class BathroomWithTimestamps:
    """Bathroom with detailed timestamps to prove parallelism"""
    
    def __init__(self, capacity=3):
        self.capacity = capacity
        self.lock = threading.Lock()
        self.condition = threading.Condition(self.lock)
        self.males_inside = 0
        self.females_inside = 0
        
    def timestamp(self):
        """Get current timestamp"""
        return datetime.now().strftime("%H:%M:%S.%f")[:-3]
    
    def enter_male(self):
        thread_name = threading.current_thread().name
        
        # ============================================================
        # PHASE 1: ACQUIRE LOCK (Sequential - one at a time)
        # ============================================================
        print(f"{self.timestamp()} | {thread_name} | 🔒 Trying to acquire lock...")
        
        with self.condition:
            print(f"{self.timestamp()} | {thread_name} | ✅ Lock acquired! Checking conditions...")
            
            while self.females_inside > 0 or self.males_inside >= self.capacity:
                print(f"{self.timestamp()} | {thread_name} | ⏳ Waiting...")
                self.condition.wait()
            
            self.males_inside += 1
            print(f"{self.timestamp()} | {thread_name} | 📊 State updated: males_inside={self.males_inside}")
            print(f"{self.timestamp()} | {thread_name} | 🔓 Releasing lock...")
        
        # ============================================================
        # PHASE 2: NO LOCK! (Parallel - multiple threads here!)
        # ============================================================
        print(f"{self.timestamp()} | {thread_name} | 🚿 USING BATHROOM (NO LOCK!) - males_inside={self.males_inside}")
        time.sleep(2.0)  # ← Multiple males sleep here AT THE SAME TIME!
        print(f"{self.timestamp()} | {thread_name} | ✅ Finished using bathroom")
        
        # ============================================================
        # PHASE 3: ACQUIRE LOCK AGAIN (Sequential - one at a time)
        # ============================================================
        print(f"{self.timestamp()} | {thread_name} | 🔒 Acquiring lock to exit...")
        
        with self.condition:
            print(f"{self.timestamp()} | {thread_name} | 🔓 Lock acquired for exit")
            self.males_inside -= 1
            print(f"{self.timestamp()} | {thread_name} | 👋 LEFT bathroom: males_inside={self.males_inside}")
            self.condition.notify_all()
            print(f"{self.timestamp()} | {thread_name} | 🔔 Notified waiting threads")


def demonstrate_parallelism():
    """Run test to prove 3 males execute in parallel"""
    print("\n" + "="*80)
    print("DEMONSTRATION: 3 Males Enter Bathroom - Watch the Timestamps!")
    print("="*80)
    print("\nIf they were SEQUENTIAL, total time would be ~6 seconds (3 × 2s)")
    print("If they are PARALLEL, total time will be ~2 seconds")
    print("\n" + "="*80 + "\n")
    
    bathroom = BathroomWithTimestamps(capacity=3)
    
    start_time = time.time()
    
    # Create 3 male threads
    threads = []
    for i in range(3):
        t = threading.Thread(name=f"Male-{i+1}", target=bathroom.enter_male)
        threads.append(t)
    
    # Start all threads quickly
    for t in threads:
        t.start()
        time.sleep(0.1)  # Small delay so output is clearer
    
    # Wait for all to complete
    for t in threads:
        t.join()
    
    end_time = time.time()
    total_time = end_time - start_time
    
    print("\n" + "="*80)
    print(f"RESULT: Total time = {total_time:.2f} seconds")
    if total_time < 3:
        print("✅ PARALLEL EXECUTION CONFIRMED! (took ~2s, not 6s)")
    else:
        print("❌ Sequential execution (something went wrong)")
    print("="*80)
    
    # Now let's prove the lock is held very briefly
    print("\n" + "="*80)
    print("KEY OBSERVATION:")
    print("  - Notice how 'USING BATHROOM' messages appear almost together")
    print("  - This proves all 3 males are sleeping at the SAME TIME")
    print("  - The lock is only held for ~0.001 seconds during state updates")
    print("  - The sleep(2s) happens WITHOUT the lock!")
    print("="*80 + "\n")


def demonstrate_lock_contention():
    """Show what happens if we INCORRECTLY hold lock during sleep"""
    print("\n" + "="*80)
    print("COUNTER-EXAMPLE: What if we held lock during sleep? (WRONG!)")
    print("="*80 + "\n")
    
    lock = threading.Lock()
    
    def bad_implementation():
        """This holds lock during work - WRONG!"""
        thread_name = threading.current_thread().name
        
        with lock:  # Lock held for entire duration - BAD!
            print(f"{datetime.now().strftime('%H:%M:%S.%f')[:-3]} | {thread_name} | Started (holding lock)")
            time.sleep(2.0)  # Still holding lock - blocking others!
            print(f"{datetime.now().strftime('%H:%M:%S.%f')[:-3]} | {thread_name} | Finished")
    
    start_time = time.time()
    
    threads = [threading.Thread(name=f"Thread-{i+1}", target=bad_implementation) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    total_time = time.time() - start_time
    
    print(f"\n{'='*80}")
    print(f"RESULT: Total time = {total_time:.2f} seconds")
    print("❌ SEQUENTIAL! Because lock was held during sleep")
    print("This is why we must release lock before doing work!")
    print("="*80 + "\n")


if __name__ == "__main__":
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║     PROOF: Condition Variables Allow Parallel Execution          ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)
    
    # Demonstrate correct parallelism
    demonstrate_parallelism()
    
    time.sleep(1)
    
    # Show what NOT to do
    demonstrate_lock_contention()
    
    print("""
    ╔══════════════════════════════════════════════════════════════════╗
    ║                         CONCLUSION                               ║
    ╠══════════════════════════════════════════════════════════════════╣
    ║  1. Lock is ONLY held during state checks/updates (~0.001s)      ║
    ║  2. Work (sleep) happens WITHOUT lock (parallel!)                ║
    ║  3. Multiple threads can be in "bathroom" simultaneously         ║
    ║  4. Condition variables enable parallel execution!               ║
    ╚══════════════════════════════════════════════════════════════════╝
    """)



