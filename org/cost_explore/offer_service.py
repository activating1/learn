import threading
from cosell.org.cost_explore.models import *


class OfferService:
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
        self.offers = []
        self._initialized = True

    def add_offer(self, offer: Offer):
        self.offers.append(offer)

    def get_offer_by_id(self, id):
        for offer in self.offers:
            if offer.id == id:
                return offer

        raise Exception(f"Offer with {id} not found")

