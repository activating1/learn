"""
FIXED SOLUTION - Three approaches to solve the problem
"""

import threading
import time
from queue import PriorityQueue, Empty


print("\n" + "="*60)
print("SOLUTION 1: Using PriorityQueue alone (RECOMMENDED)")
print("="*60)

class TaskScheduler1:
    def __init__(self, num_workers):
        self.queue = PriorityQueue()
        self.workers = []
        self.stop_flag = threading.Event()
        
        # Start worker threads
        for i in range(num_workers):
            worker = threading.Thread(
                name=f"Worker-{i+1}", 
                target=self.execute,
                daemon=True
            )
            worker.start()
            self.workers.append(worker)
    
    def add_task(self, name, priority):
        print(f"Adding task {name} with priority {priority}")
        self.queue.put((priority, name))
    
    def execute(self):
        while not self.stop_flag.is_set():
            try:
                # PriorityQueue.get() blocks until item available
                # No need for Condition variable!
                priority, task_name = self.queue.get(timeout=0.5)

                print(f"Executing {task_name} (priority={priority})")
                time.sleep(0.5)  # Simulate work
                print(f"{threading.current_thread().name} completed {task_name}")
                self.queue.task_done()
            except Empty:
                continue  # Queue empty, check stop_flag and retry
    
    def shutdown(self):
        self.queue.jo
        self.stop_flag.set()
        for worker in self.workers:
            worker.join()


# Test Solution 1
print("\nRunning test...")
scheduler1 = TaskScheduler1(num_workers=2)
scheduler1.add_task("Task A", 2)
scheduler1.add_task("Task B", 1)
scheduler1.add_task("Task C", 3)
scheduler1.add_task("Task D", 2)
scheduler1.add_task("Task E", 1)
time.sleep(0.1)  # Let tasks be added
scheduler1.shutdown()
print("✅ Solution 1 completed!\n")


print("="*60)
print("SOLUTION 2: Using Condition Variable (if required)")
print("="*60)

class TaskScheduler2:
    def __init__(self, num_workers):
        self.condition = threading.Condition()
        self.tasks = []  # Use list, not PriorityQueue
        self.workers = []
        self.stop_flag = False
        
        for i in range(num_workers):
            worker = threading.Thread(
                name=f"Worker-{i+1}",
                target=self.execute,
                daemon=True
            )
            worker.start()
            self.workers.append(worker)
    
    def add_task(self, name, priority):
        print(f"Adding task {name} with priority {priority}")
        with self.condition:
            self.tasks.append((priority, name))
            self.tasks.sort()  # Keep sorted by priority
            self.condition.notify()  # Wake one worker
    
    def execute(self):
        while True:
            with self.condition:
                # Wait while queue is empty AND not stopping
                while not self.tasks and not self.stop_flag:
                    self.condition.wait()
                
                if self.stop_flag and not self.tasks:
                    break  # Exit if stopping and no more tasks
                
                if self.tasks:
                    priority, task_name = self.tasks.pop(0)
                else:
                    continue
            
            # Process task OUTSIDE the lock
            print(f"Executing {task_name} (priority={priority})")
            time.sleep(0.5)
            print(f"{threading.current_thread().name} completed {task_name}")
    
    def shutdown(self):
        with self.condition:
            self.stop_flag = True
            self.condition.notify_all()
        
        for worker in self.workers:
            worker.join()


# Test Solution 2
print("\nRunning test...")
scheduler2 = TaskScheduler2(num_workers=2)
scheduler2.add_task("Task A", 2)
scheduler2.add_task("Task B", 1)
scheduler2.add_task("Task C", 3)
scheduler2.add_task("Task D", 2)
scheduler2.add_task("Task E", 1)
time.sleep(0.1)
scheduler2.shutdown()
print("✅ Solution 2 completed!\n")


print("="*60)
print("SOLUTION 3: Your approach FIXED")
print("="*60)

class TaskScheduler3:
    def __init__(self, num_workers):
        self.condition = threading.Condition()
        self.queue = PriorityQueue()
        self.workers = []
        self.stop_flag = False
        
        for i in range(num_workers):
            worker = threading.Thread(
                name=f"Worker-{i+1}",
                target=self.execute,
                daemon=True
            )
            worker.start()
            self.workers.append(worker)
    
    def add_task(self, name, priority):
        print(f"Adding task {name} with priority {priority}")
        self.queue.put((priority, name))
        with self.condition:
            self.condition.notify()  # Notify AFTER adding to queue
    
    def execute(self):
        while True:
            with self.condition:
                # Wait while queue is empty
                while self.queue.empty() and not self.stop_flag:
                    self.condition.wait()
                
                if self.stop_flag and self.queue.empty():
                    break
            
            # Get from queue OUTSIDE the condition lock
            # But this creates a race condition!
            # Use try-except to handle it
            try:
                priority, task_name = self.queue.get(block=False)
            except:
                continue  # Queue was emptied by another thread
            
            print(f"Executing {task_name} (priority={priority})")
            time.sleep(0.5)
            print(f"{threading.current_thread().name} completed {task_name}")
            self.queue.task_done()
    
    def shutdown(self):
        self.queue.join()
        with self.condition:
            self.stop_flag = True
            self.condition.notify_all()
        for worker in self.workers:
            worker.join()


# Test Solution 3
print("\nRunning test...")
scheduler3 = TaskScheduler3(num_workers=2)
scheduler3.add_task("Task A", 2)
scheduler3.add_task("Task B", 1)
scheduler3.add_task("Task C", 3)
scheduler3.add_task("Task D", 2)
scheduler3.add_task("Task E", 1)
time.sleep(0.1)
scheduler3.shutdown()
print("✅ Solution 3 completed!\n")

print("="*60)
print("All solutions completed successfully!")
print("="*60)


