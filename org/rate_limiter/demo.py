from cosell.org.rate_limiter.main import MainService
from cosell.org.rate_limiter.models import *
from cosell.org.rate_limiter.middleware import Middleware
import time

from cosell.org.rate_limiter.rate_limiter import TokenBucketRateLimiter, FixedBucketRateLimiter, FixedWindowRateLimiter, SlidingWindowRateLimiter

rate_limiting = TokenBucketRateLimiter(rate_of_processing=1, queue_limit=3)
rate_limiting_2 = FixedBucketRateLimiter(rate_of_refill=1, queue_limit=3)
rate_limiting_3 = FixedWindowRateLimiter(window_duration=1, window_limit=3)
rate_limiting_4 = SlidingWindowRateLimiter(window_duration=1, window_limit=3)
main_service = MainService()
middleware = Middleware(rate_limiting_service=rate_limiting, main_service=main_service)

user1 = User(id=1, name="Nikhil")
user2 = User(id=2, name="Parag")

request1 = Request(id=1)
request2 = Request(id=2)
request3 = Request(id=3)
request4 = Request(id=4)
request5 = Request(id=5)
request6 = Request(id=6)
request7 = Request(id=7)
request8 = Request(id=8)
request9 = Request(id=9)

middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)
time.sleep(1.01)
middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)
middleware.handle_request(request1, user1)