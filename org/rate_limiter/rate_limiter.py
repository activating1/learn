import threading
from abc import ABC, abstractmethod
from collections import deque, defaultdict
from time import time



class BaseRateLimiter(ABC):
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    @abstractmethod
    def check_if_request_is_allowed(self, request, user):
        pass


# class TokenBucketRateLimiter(BaseRateLimiter):
#
#     def __init__(self, rate_of_processing, queue_limit):
#         if hasattr(self, "_initialised"):
#             return
#
#         self.user_id_to_details = {}
#         self.user_locks = {}
#         self.queue_limit = queue_limit
#         self.request_process_rate = rate_of_processing
#         self._initialised = True
#
#     def get_user_lock(self, user_id):
#         if user_id in self.user_locks:
#             return self.user_locks.get(user_id)
#         with self._creation_lock:
#             if user_id not in self.user_locks:
#                 self.user_locks[user_id] = threading.Lock()
#         return self.user_locks[user_id]
#
#     def get_user_details(self, user_id):
#         if user_id in self.user_id_to_details:
#             return self.user_id_to_details[user_id]
#         self.user_id_to_details[user_id] = {"request_count": 0, "last_request_time": time()}
#         return self.user_id_to_details[user_id]
#
#     def check_if_request_is_allowed(self, request, user):
#         user_lock = self.get_user_lock(user.id)
#
#
#         with user_lock:
#             curr_time = time()
#             user_details = self.get_user_details(user_id=user.id)
#             time_bw_last_call = curr_time - user_details.get("last_request_time")
#             user_details["last_request_time"] = curr_time
#             total_processed_requests = time_bw_last_call*self.request_process_rate
#             print(f"Time difference was {time_bw_last_call}, dropping {total_processed_requests} requests")
#             request_count = max(user_details.get("request_count") - total_processed_requests, 0)
#
#             print(f"Total request in queue is {request_count}")
#
#             if request_count + 1 <= self.queue_limit:
#                 request_count += 1
#                 user_details["request_count"] = request_count
#                 return True
#             print(f"Queue size is {self.queue_limit}, request in queue {request_count}, dropping this request.")
#             user_details["request_count"] = request_count
#             return False


class TokenBucketRateLimiter(BaseRateLimiter):
    def __init__(self, rate_of_refill, queue_limit):
        if hasattr(self, "_initialised"):
            return

        self.request_count = 0
        self.queue_limit = queue_limit
        self.rate_of_refill = rate_of_refill
        self.last_request_time = time()
        self._initialised = True

    def check_if_request_is_allowed(self, request, user):
        curr_time = time()
        time_bw_last_call = int(curr_time - self.last_request_time)
        self.last_request_time = curr_time
        request_to_be_refilled = self.rate_of_refill*time_bw_last_call
        print(f"Time difference was {time_bw_last_call}, adding {request_to_be_refilled} tokens")
        self.request_count = min(self.queue_limit, self.request_count + request_to_be_refilled)
        print(f"Updated request count are {self.request_count}")

        if self.request_count>0:
            self.request_count-=1
            return True
        return False


class FixedWindowRateLimiter(BaseRateLimiter):

    def __init__(self, window_duration, window_limit):
        if hasattr(self, "_initialised"):
            return

        self.request_count = 0
        self.queue_limit = window_limit
        self.window_duration = window_duration
        self.last_allowed_request_time = time()
        self._initialised = True

    def check_if_request_is_allowed(self, request, user):
        curr_time = time()
        time_bw_last_request = curr_time - self.last_allowed_request_time

        print(f"Time difference was {time_bw_last_request}")
        if time_bw_last_request > self.window_duration:
            print(f"updating request count to 0")
            self.request_count = 0

        if self.request_count < self.queue_limit:
            print("allowing request, ", self.request_count)
            self.last_allowed_request_time = curr_time
            self.request_count+=1
            return True

        return False


class SlidingWindowRateLimiter(BaseRateLimiter):

    def __init__(self, window_duration, window_limit):
        if hasattr(self, "_initialised"):
            return

        self.request_window = deque()
        self.window_limit = window_limit
        self.window_duration = window_duration
        self._initialised = True

    def check_if_request_is_allowed(self, request, user):
        ideal_window_start = time() - self.window_duration

        while self.request_window and self.request_window[0][1]<ideal_window_start:
            self.request_window.popleft()

        if len(self.request_window) < self.window_limit:
            self.request_window.append((request, time()))
            return True
        return False
