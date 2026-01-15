"""\
Cost Explorer
Imagine you are working on payments team at Atlassian. A customer subscribes to Jira and is interested in exploring
 how much it ‘ill cost them to keep using the product for the rest of the year
Your task is to develop a COstExplorer that calculates the total cost a customer has to pay in a unit year .
 This means that at any day of the year they should be able to get a provisional report giving monthly/yearly cost estimated.
CostExplorer should be able to provide a report of –

Monthly cost (Generate a bill for each month, including bill amount for future months for the unit year)
Yearly cost estimated(for the unit year)
"""
import datetime

from cosell.org.cost_explore.subscription_service import SubscriptionService

"""
get_yearly_cost_for_the_unit_year
get_monthly_cost_
offer create karo, user accept offer subscripiton starts with some price, then for next 12 month it caluclatest for each subscripiton 
"""

from cosell.org.cost_explore.models import *
from cosell.org.cost_explore.offer_service import *
from cosell.org.cost_explore.subscription_service import *
from cosell.org.cost_explore.cost_explorer import *

user1 = User(name="Nikhil")
user2 = User(name="Parag")

jira_offer = Offer(
    id=1,
    name="Jira",
    tiers=[
        Tier(
            tier=Duration.MONTHLY,
            charge=5
        )
    ]
)

bitbucket_offer = Offer(
    id=1,
    name="Bitbucket",
    tiers=[
        Tier(
            tier=Duration.MONTHLY,
            charge=10
        )
    ]
)


confluence_offer = Offer(
    id=1,
    name="Confluence",
    tiers=[
        Tier(
            tier=Duration.MONTHLY,
            charge=20
        )
    ]
)
offer_service = OfferService()
offer_service.add_offer(jira_offer)
offer_service.add_offer(confluence_offer)
offer_service.add_offer(bitbucket_offer)

subscription_service = SubscriptionService()

subscription1 = subscription_service.accept_a_offer(user=user1, offer=jira_offer, billing=Duration.MONTHLY)
subscription3 = subscription_service.accept_a_offer(user=user1, offer=bitbucket_offer, billing=Duration.MONTHLY)

subscription2 = subscription_service.accept_a_offer(user=user2, offer=confluence_offer, billing=Duration.MONTHLY)
subscription4 = subscription_service.accept_a_offer(user=user2, offer=bitbucket_offer, billing=Duration.MONTHLY)


billing_service = BillingService()
billing1 = billing_service.add_billing(Billing(date=datetime.datetime.now().date()-relativedelta(months=1), amount=5, subscription=subscription1))
cost_explorer_service = CostExplorerService(subscription_service=subscription_service, offer_service=offer_service, billing_service=billing_service)
print(cost_explorer_service.get_older_billings(subscription1))
print(cost_explorer_service.get_older_billings(subscription2))

print(cost_explorer_service.get_unit_year_billing_projection(subscription=subscription1))
print(cost_explorer_service.get_monthly_breakdown_for_a_year(subscription=subscription1))
