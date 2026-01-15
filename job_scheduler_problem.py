"""Problem:
You need to implement a concurrent task scheduler that can schedule and execute multiple tasks concurrently using multiple threads. The task scheduler should allow adding tasks with associated priorities, and the tasks with higher priority should be executed before the tasks with lower priority. The program should ensure efficient utilization of resources and proper synchronization among the threads.

Requirements:
The task scheduler should have a fixed number of worker threads that are responsible for executing the tasks.
Each task should have an associated priority value (integer) indicating its priority. The lower the value, the higher the priority.
Tasks with higher priority values should be executed before the tasks with lower priority values.
The task scheduler should ensure that only one task is executed at a time by a worker thread.
The task scheduler should provide a method to add tasks with their priority to the scheduler.
The task scheduler should execute the tasks concurrently using multiple worker threads.
The task scheduler should print the execution order of the tasks as they are completed.
Example:

TaskScheduler scheduler = new TaskScheduler(3);

scheduler.addTask("Task A", 2);
scheduler.addTask("Task B", 1);
scheduler.addTask("Task C", 3);
scheduler.addTask("Task D", 2);
scheduler.addTask("Task E", 1);

scheduler.start();
Output:

Executing Task B
Executing Task E
Executing Task A
Executing Task D
Executing Task C
"""

import threading
import time
from queue import PriorityQueue


class TaskScheduler:
    def __init__(self):
        self.condition = threading.Condition()
        self.queue = PriorityQueue(maxsize=10)
        self.event = threading.Event()
        self.thead1 = threading.Thread(name="Thread 1", target=self.execute)
        self.thead2 = threading.Thread(name="Thread 2", target=self.execute)

    def start(self):
        self.thead1.start()
        self.thead2.start()

    def add_task(self, name, priority):
        print(f"Adding {(priority, name)} in the queue")
        self.queue.put((priority, name))

    def execute(self):
        while not self.event.is_set():
            try:
                item = self.queue.get(timeout=0.5)
            except Exception:
                print(f"{threading.current_thread().name} raising exception")
                continue
            print(f"{threading.current_thread().name} executing task {item} ")
            time.sleep(1)
            print(f"{threading.current_thread().name} completed task {item} ")
            self.queue.task_done()

    def shutdown(self):
        self.queue.join()
        self.event.set()
        self.thead1.join()
        self.thead2.join()


task_scheduler = TaskScheduler()

task_scheduler.add_task("Task A", 2)
task_scheduler.add_task("Task B", 1)
task_scheduler.add_task("Task C", 3)
task_scheduler.add_task("Task D", 2)
task_scheduler.add_task("Task E", 1)

task_scheduler.start()

time.sleep(5)
print("Shutting down workers")
task_scheduler.shutdown()
