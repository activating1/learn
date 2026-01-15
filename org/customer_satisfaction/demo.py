"""
a) Imagine we have a customer support ticketing system. The system allows customers to rate the support agent out of 5.
To start with, write a function which accepts a rating, and another which will show me all of the agents and
the average rating each one has received, ordered highest to lowest.
b) Currently your solution does not account for what happens if two agents have the same average rating.
What options are there for handling ties and how can we implement that in code?
c) Now I want to be able to see who the best agents are each month. Change the implementation so I can get that information.
d) Write a new function that will allow me to export of each agent’s average ratings per month. You can export in any format you like- for example csv,json or xml.
e) Make it return the average ratings unsorted./ Make it return the total rating for each agent without the average

"""
from datetime import datetime, timedelta

"""
Requirements:
1. Rating the agent is required.
2. fn which accpet a rating for a agent 
3. fn to show all the agents ordered 
"""

from cosell.org.customer_satisfaction.service.agent_rating import AgentRatingService
from cosell.org.customer_satisfaction.models import *

service = AgentRatingService()

ram_user = User(name="Ram", id=1)
shyam_user = User(name="Shyam", id=2)
nikhil_user = User(name="Nikhil", id=3)

support_agent = Agent(name="Support", id=1)
solution_agent = Agent(name="Solution", id=2)
helper_agent = Agent(name="Helper", id=3)

service.add_agent(solution_agent)
service.add_agent(helper_agent)
service.add_agent(support_agent)

service.rate_a_agent(
    support_agent, rating=Rating(user=ram_user, rating=2, rated_at=datetime.now()-timedelta(days=66))
)
service.rate_a_agent(
    solution_agent, rating=Rating(user=ram_user, rating=3, rated_at=datetime.now()-timedelta(days=66))
)
service.rate_a_agent(
    helper_agent, rating=Rating(user=ram_user, rating=3, rated_at=datetime.now()-timedelta(days=66))
)
service.rate_a_agent(
    support_agent, rating=Rating(user=shyam_user, rating=2, rated_at=datetime.now()-timedelta(days=34))
)
service.rate_a_agent(
    solution_agent, rating=Rating(user=shyam_user, rating=2, rated_at=datetime.now()-timedelta(days=34)))
service.rate_a_agent(
    helper_agent, rating=Rating(user=shyam_user, rating=2, rated_at=datetime.now()-timedelta(days=34)))
service.rate_a_agent(
    helper_agent, rating=Rating(user=nikhil_user, rating=2, rated_at=datetime.now())
)
service.rate_a_agent(
    support_agent, rating=Rating(user=nikhil_user, rating=2, rated_at=datetime.now())
)
service.rate_a_agent(
    solution_agent, rating=Rating(user=nikhil_user, rating=2, rated_at=datetime.now())
)


service.get_average_ratings_of_all_agents()

service.get_average_rating_for_last_n_months(n=3)

service.get_average_rating_for_last_n_months(n=4)

service.get_ratings_for_all_agents()