import threading
from dateutil.relativedelta import relativedelta
from django.utils.timezone import timezone

from cosell.org.cost_explore.billing_service import BillingService
from cosell.org.cost_explore.models import *
from cosell.org.cost_explore.offer_service import *
from cosell.org.cost_explore.subscription_service import *
import datetime

class CostExplorerService:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, subscription_service, offer_service, billing_service):
        if hasattr(self, "_initialized"):
            return
        self.subscription_service = subscription_service
        self.offer_service = offer_service
        self.billing_service: BillingService = billing_service
        self._initialized = True

    def get_older_billings(self, subscription):
        billings = self.billing_service.get_older_billings(subscription)
        return {
            bill.date: bill.amount
            for bill in billings
        }

    def get_unit_year_billing_projection(self, subscription):
        projected = self.subscription_service.get_yearly_projection(subscription=subscription)
        billed = self.billing_service.get_billed_amount_in_current_year(subscription=subscription)
        return {
            "Projected": projected,
            "Billed": billed,
            "Pending": projected-billed
        }

    def get_monthly_breakdown_for_a_year(self, subscription):
        current_year = datetime.datetime.now().year
        monthly_cost = subscription.offer.get_cost_for_a_tier(Duration.MONTHLY)
        report = []
        for i in range(1, 13):
            monthly_bill = self.billing_service.get_billing_for_a_month_year(month=i, year=current_year, subscription=subscription)
            if monthly_bill:
                report.append(
                    {
                        monthly_bill.date: {
                            "amount": monthly_bill.amount,
                            "status": "Paid"
                        }
                    }
                )
            else:
                report.append(
                    {
                        f"Month = {i}, Year = {current_year}":{
                            "amount": monthly_cost,
                            "status": "Pending"
                        }
                    }
                )

        return report
