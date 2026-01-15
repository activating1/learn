import datetime
import threading
from cosell.org.cost_explore.models import Billing, Subscription

class BillingService:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self) -> None:
        if hasattr(self, "_initialized"):
            return
        self.billings: list[Billing] = []
        self._initialized = True

    def add_billing(self, billing: Billing):
        self.billings.append(billing)

    def get_billing_by_id(self, id: int):
        for billing in self.billings:
            if billing.id == id:
                return billing
    
    def get_older_billings(self, subscription: Subscription):
        older_billings = []
        for billing in self.billings:
            if billing.subscription == subscription:
                older_billings.append(billing)
        return older_billings

    def get_billed_amount_in_current_year(self, subscription: Subscription):
        older_billings = []
        current_year = datetime.datetime.now().year
        for billing in self.billings:
            if billing.subscription == subscription and billing.date.year == current_year:
                older_billings.append(billing)
        return sum([bill.amount for bill in older_billings])

    def get_billing_for_a_month_year(self, month, year, subscription):
        for bill in self.billings:
            if bill.subscription == subscription and bill.date.month == month and bill.date.year == year:
                return bill

        return None