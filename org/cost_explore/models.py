from datetime import datetime
from enum import Enum

from pydantic import BaseModel


class Duration(Enum):
    MONTHLY = "Monthly"
    YEARLY = "Yearly"


class Tier(BaseModel):
    charge: int
    tier: Duration


class Offer(BaseModel):
    id: int
    name: str
    tiers: list[Tier]

    def get_cost_for_a_tier(self, _tier):
        for tier in self.tiers:
            if tier.tier == _tier:
                return tier.charge


class Subscription(BaseModel):
    id: int
    user: "User"
    offer: "Offer"
    accepted_at: datetime
    start_at: datetime
    billing: Duration


class User(BaseModel):
    name: str


class Billing(BaseModel):
    date: datetime
    amount: int
    subscription: Subscription
    