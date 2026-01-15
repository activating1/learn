"""
Demonstration: How queue.join() and queue.get() interact (or don't!)
"""

import threading
import time
from queue import Queue, Empty


print("="*70)
print("SCENARIO 1: Without daemon=True and without stop_flag")
print("="*70)

class BrokenScheduler:
    def __init__(self):
        self.queue = Queue()
        self.worker = threading.Thread(target=self.execute, daemon=False)  # NOT daemon
        self.worker.start()
    
    def add_task(self, task):
        print(f"Adding task: {task}")
        self.queue.put(task)
    
    def execute(self):
        print("Worker started and waiting for tasks...")
        while True:
            print("waiting at queue")
            item = self.queue.get()  # BLOCKS HERE when queue is empty
            print(f"Processing: {item}")
            time.sleep(0.5)
            print(f"Completed: {item}")
            self.queue.task_done()
            print("Marked task done")
    
    def shutdown(self):
        print("\n🔴 Calling queue.join()...")
        self.queue.join()  # Waits for all tasks to be done
        print("✅ queue.join() completed (all tasks done)")
        
        print("🔴 Now calling worker.join()...")
        print("⚠️  This will HANG FOREVER because worker is stuck in queue.get()!")
        self.worker.join(timeout=2)  # Give it 2 seconds
        if self.worker.is_alive():
            print("❌ Worker is STILL ALIVE! join() didn't stop it!")
            print("❌ Worker is blocked on queue.get() waiting for items that will never come")
        else:
            print("✅ Worker exited")


print("\nTest Case 1: Worker gets stuck\n")
scheduler1 = BrokenScheduler()
scheduler1.add_task("Task 1")
scheduler1.add_task("Task 2")
time.sleep(1.5)  # Let tasks complete
scheduler1.shutdown()
print("\n⚠️  Main thread will exit, but worker thread is STILL RUNNING!\n")
time.sleep(1)


print("\n" + "="*70)
print("SCENARIO 2: With daemon=True (worker dies when main exits)")
print("="*70)

class DaemonScheduler:
    def __init__(self):
        self.queue = Queue()
        self.worker = threading.Thread(target=self.execute, daemon=True)  # daemon=True
        self.worker.start()
    
    def add_task(self, task):
        print(f"Adding task: {task}")
        self.queue.put(task)
    
    def execute(self):
        print("Daemon worker started and waiting for tasks...")
        while True:
            item = self.queue.get()
            print(f"Processing: {item}")
            time.sleep(0.5)
            print(f"Completed: {item}")
            self.queue.task_done()
    
    def shutdown(self):
        print("\n🔴 Calling queue.join()...")
        self.queue.join()
        print("✅ queue.join() completed")
        print("✅ Since worker is daemon, it will die when main thread exits")


print("\nTest Case 2: Daemon thread\n")
scheduler2 = DaemonScheduler()
scheduler2.add_task("Task A")
scheduler2.add_task("Task B")
time.sleep(1.5)
scheduler2.shutdown()
print("✅ Main thread can exit cleanly (daemon dies automatically)\n")


print("="*70)
print("SCENARIO 3: With stop_flag + timeout (proper solution)")
print("="*70)

class ProperScheduler:
    def __init__(self):
        self.queue = Queue()
        self.stop_flag = threading.Event()
        self.worker = threading.Thread(target=self.execute, daemon=False)
        self.worker.start()
    
    def add_task(self, task):
        print(f"Adding task: {task}")
        self.queue.put(task)
    
    def execute(self):
        print("Worker started with stop_flag checking...")
        while not self.stop_flag.is_set():
            try:
                # Use timeout so we can periodically check stop_flag
                item = self.queue.get(timeout=0.5)
                print(f"Processing: {item}")
                time.sleep(0.5)
                print(f"Completed: {item}")
                self.queue.task_done()
            except Empty:
                # Queue is empty, loop back to check stop_flag
                continue
        print("✅ Worker detected stop_flag and exiting gracefully")
    
    def shutdown(self):
        print("\n🔴 Calling queue.join()...")
        self.queue.join()
        print("✅ queue.join() completed")
        
        print("🔴 Setting stop_flag...")
        self.stop_flag.set()
        
        print("🔴 Calling worker.join()...")
        self.worker.join(timeout=2)
        if self.worker.is_alive():
            print("❌ Worker is still alive!")
        else:
            print("✅ Worker exited cleanly!")


print("\nTest Case 3: Proper shutdown\n")
scheduler3 = ProperScheduler()
scheduler3.add_task("Task X")
scheduler3.add_task("Task Y")
time.sleep(1.5)
scheduler3.shutdown()
print()


print("="*70)
print("WHAT queue.join() ACTUALLY DOES")
print("="*70)
print("""
queue.join() internals:
    def join(self):
        with self.all_tasks_done:
            while self.unfinished_tasks:
                self.all_tasks_done.wait()  # Waits here until all task_done() called

Key points:
1. queue.join() only waits for unfinished_tasks counter to reach 0
2. Each queue.get() increments unfinished_tasks
3. Each queue.task_done() decrements unfinished_tasks
4. queue.join() does NOT interact with threads blocked on queue.get()
5. Threads blocked on queue.get() will wait FOREVER if no items come

Why stop_flag is needed:
- Workers loop forever with while True
- If queue is empty, workers block on queue.get()
- queue.join() completes (all tasks done)
- But workers are STILL BLOCKED on queue.get()!
- worker.join() will hang forever waiting for worker to exit
- stop_flag + timeout lets workers check: "Should I keep waiting or exit?"

Answer to your question:
queue.join() does NOT "influence" workers waiting on queue.get()!
They are separate mechanisms that don't interact.
That's WHY we need stop_flag + timeout OR daemon threads!
""")


