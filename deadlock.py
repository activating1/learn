import threading
from collections import deque

queue = []
cond = threading.Condition()

"""
class Queue:
    def __init__(self, maxsize):
        self.max_size = maxsize
        self.size_semaphore = threading.Semaphore(maxsize)
        self.empty_semaphore = threading.Semaphore(0)
        self.queue = deque()
    
    def add(self, item):
        self.size_semaphore.acquire()
        self.queue.append(item)
        self.empty_semaphore.release()
    
    def pop(self):
        self.empty_semaphore.release()
        self.queue.pop()
        self.size_semaphore.acquire()

Queue via semaphore
        """

"""
Queue via Condition 

"""


# class Queue:
#     def __init__(self, maxsize):
#         self.max_size = maxsize
#         self.queue = deque()
#         self.mutex = threading.Lock()
#         self.not_full = threading.Condition(self.mutex)
#         self.not_empty = threading.Condition(self.mutex)

#     def add(self, item):
#         with self.not_full:
#             while len(self.queue) == self.max_size:
#                 self.not_full.wait()

#             self.queue.append(item)
#             self.not_empty.notify()

#     def pop(self):
#         with self.not_empty:
#             while not self.queue:
#                 self.not_empty.wait()
#             item =self.queue.popleft()
#             self.not_full.notify()
#             return item


# from queue import Queue

def producer():
    for i in range(5):
        with cond:
            queue.append(i)
            # forgot to notify()
            print(f"Produced {i}")
            cond.notify()
    queue.append(None)

def consumer():
    while True:
        with cond:
            while not queue:
                print("Cond is waiting")
                cond.wait()
                print("Cond is released")
            item = queue.pop(0)
            if item is None:
                print("Item found none")
                break
            print(f"Consumed {item}")

t1 = threading.Thread(target=consumer)
t2 = threading.Thread(target=producer)
t1.start(); t2.start()
t1.join(); t2.join()
