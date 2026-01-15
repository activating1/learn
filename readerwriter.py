from collections import deque
import threading


class ReaderWriter:
    def __init__(self):
        self._lock = threading.Lock()
        self.reader = threading.Condition(self._lock)
        self.writer = threading.Condition(self._lock)
        self.reader_count = 0
        self._writer_writing = False

    def acquire_reader(self):
        with self._lock:
            while self._writer_writing:
                self.reader.wait()
            self.reader_count+=1

    def release_reader(self):
        with self._lock:
            self.reader_count -= 1
            if self.reader_count == 0:
                self.writer.notify()

    def acquire_writer(self):
        with self._lock:
            while self._writer_writing or self.reader_count > 0:
                self.writer.wait()
            self._writer_writing = True

    def release_writer(self):
        with self._lock:
            self._writer_writing = False

            self.writer.notify()
            self.reader.notify_all()



class Bathroom:
    def __init__(self):
        self._lock = threading.Lock()
        self.male_entry = threading.Condition(self._lock)
        self.female_entry = threading.Condition(self._lock)
        self.male_inside = 0
        self.female_inside = 0

    def acquire_male_lock(self):
        with self._lock:
            while self.female_inside > 0 or self.male_inside >= 3:
                self.male_entry.wait()
            self.male_inside += 1

    def release_male_lock(self):
        with self._lock:
            self.male_inside -= 1

            if self.male_inside == 0:
                self.female_entry.notify_all()
                self.male_entry.notify_all()

    def acquire_female_lock(self):
        with self._lock:
            while self.male_inside > 0 or self.female_inside >= 3:
                self.female_entry.wait()
            self.female_inside += 1

    def release_female_lock(self):
        with self._lock:
            self.female_inside -= 1

            if self.female_inside == 0:
                self.male_entry.notify_all()
                self.female_entry.notify_all()

    def enter_male(self):
        self.acquire_male_lock()
        # male spenfing time
        self.release_male_lock()

    def enter_female(self):
        self.acquire_female_lock()
        # female spenfing time
        self.release_female_lock()
        

class SimpleQueue:
    """Simple thread-safe queue (no concurrent reads)."""
    
    def __init__(self, max_size=10):
        self._lock = threading.Lock()
        self.not_full = threading.Condition(self._lock)
        self.not_empty = threading.Condition(self._lock)
        self._queue = deque()
        self.max_size = max_size
    
    def add(self, item):
        with self._lock:
            while len(self._queue) >= self.max_size:
                self.not_full.wait()
            self._queue.append(item)
            self.not_empty.notify()
    
    def get(self):
        with self._lock:
            while len(self._queue) == 0:
                self.not_empty.wait()
            val = self._queue.popleft()  # FIX: Use popleft() for FIFO
            self.not_full.notify()  # FIX: Use notify(), not wait()
            return val
    
    def size(self):
        with self._lock:  # Still thread-safe, just not concurrent
            return len(self._queue)
    
    def peek(self):
        with self._lock:
            return self._queue[0] if self._queue else None


from queue import PriorityQueue, Queue
def producer(queue):
    for i in range(10):
        queue.put(i)
        print(f"Produced {i}")
    
    queue.put(None)

def consumer(queue):
    while True:
        item = queue.get()
        print(f"Consumed {item}")
        time.sleep(1)

        queue.task_done()

import time

class JobScheduler:
    def __init__(self):
        self.queue = PriorityQueue(maxsize=10)
        self.thread1 = threading.Thread(target=self.execute)
        self.thread2 = threading.Thread(target=self.execute)
        self.stop_flag = threading.Event()

    def add_task(self, task, priority):
        self.queue.put((priority, task))

    def execute(self):
        while not self.stop_flag.is_set():
            try:
                item = self.queue.get(timeout=0.5)
            except Exception:
                print(f"Thread {threading.current_thread().name} raising exception")
                continue
            print(f"Thread {threading.current_thread().name} executing task {item}")
            time.sleep(1)
            print(f"Thread {threading.current_thread().name} completed task {item}")
            self.queue.task_done()
    
    def shutdown(self):
        self.stop_flag.set()
        self.queue.join()
        self.thread1.join()
        self.thread2.join()


job_scheduler = JobScheduler()
job_scheduler.add_task("Task A", 1)
job_scheduler.add_task("Task B", 2)
job_scheduler.add_task("Task C", 3)
job_scheduler.add_task("Task D", 4)
job_scheduler.add_task("Task E", 5)
job_scheduler.start()
time.sleep(10)
job_scheduler.shutdown()


class Webcrawler:
    def __init__(self, html_parser):
        self.queue = Queue()
        self.thread1 = threading.Thread(target=self.execute)
        self.thread2 = threading.Thread(target=self.execute)
        self.stop_flag = threading.Event()
        self.html_parser = html_parser
        self.visited = {}
        self.lock = threading.Lock()

    def add_url(self, url):
        self.queue.put(url)

    def execute(self):
        while not self.stop_flag.is_set():
            try:
                url = self.queue.get(timeout=0.5)
            except Exception:
                continue

            with self.lock:
                self.visited[url] = True

            new_urls = self.html_parser.parse(url) # Dummy

            for url in new_urls:
                with self.lock:
                    if url not in self.visited:
                        self.visited[url] = True  # ← ADD THIS
                        self.queue.put(url)
            self.queue.task_done()

    def start(self):
        self.thread1.start()
        self.thread2.start()

    def shutdown(self):
        self.queue.join()
        self.stop_flag.set()
        self.thread1.join()
        self.thread2.join()

