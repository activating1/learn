import threading
from datetime import timedelta

from cosell.org.cost_explore.models import *


class SubscriptionService:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, "_initialized"):
            return
        self.users = []
        self.subscriptions = []
        self._initialized = True

    def add_user(self, user):
        self.users.append(user)

    def accept_a_offer(self, offer, user, billing):
        subscription = Subscription(
            id=len(self.subscriptions) + 1,
            offer=offer,
            user=user,
            accepted_at=datetime.now() - timedelta(days=70), # assuming it has accepted 70 days back.
            start_at=datetime.now(),
            billing=billing
        )
        self.subscriptions.append(subscription)
        print("Subscription created successfully.")

        return subscription

    def get_yearly_projection(self, subscription):
        if subscription.billing == Duration.MONTHLY:
            return subscription.offer.get_cost_for_a_tier(Duration.MONTHLY)*12
        else:
            subscription.offer.get_cost_for_a_tier(Duration.YEARLY)
