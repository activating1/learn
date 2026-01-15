"""
API Rate Limiter (most common, always appears):

X requests per Y seconds (implement trial in IDE, handle edge cases, and scaling)

Variants: Fixed window, Sliding window, Token bucket, Credit system for bursty traffic, Per-customer/IP rate limiting, Premium user handling

Thread-safe design required, with test cases and extensibility

"""

import threading
from abc import ABC, abstractmethod
from time import time
from cosell.org.rate_limiter.rate_limiter import BaseRateLimiter, TokenBucketRateLimiter
from cosell.org.rate_limiter.main import MainService


class Middleware:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, rate_limiting_service, main_service):
        if hasattr(self, "_initialised"):
            return

        self.rate_limiter_service = rate_limiting_service
        self.main_service = main_service
        self._initialised = True

    def handle_request(self, request, user):
        if self.rate_limiter_service.check_if_request_is_allowed(request, user):
            print("Processing request")
            self.main_service.take_action()
            return
        print("Rquest dropped due to multiple request in very short span, please try again.")
