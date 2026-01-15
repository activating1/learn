import threading
from collections import defaultdict
from datetime import datetime

from cosell.org.customer_satisfaction.models.agent import Agent, Rating
from cosell.org.customer_satisfaction.models.user import User


class AgentRatingService:
    _instance = None
    _creation_lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            with cls._creation_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        self.users = []
        self.agents = []

    def add_agent(self, agent: Agent):
        self.agents.append(agent)

    def rate_a_agent(self, agent: Agent, rating: Rating):
        agent.ratings.append(rating)
        agent.last_rated_time = datetime.now()

    def get_average_ratings_of_all_agents(self):
        self.agents.sort(key=lambda x: (x.average_rating, x.last_rated_time))
        for agent in self.agents:
            print(f"{agent.name}: {agent.average_rating}")

    def get_average_rating_for_last_n_months(self, n):
        curr_month = datetime.now().month
        curr_year = datetime.now().year
        rating_dict = defaultdict(list)
        for i in range(n):
            for agent in self.agents:
                rating_dict[(curr_month-i, curr_year)].append(
                    (agent.get_average_rating_for_a_month(month=curr_month - i, year=curr_year), agent.id,)
                )
        data = []
        for key, val in rating_dict.items():
            data.append(
                {
                    "name":agent.name,
                    "month":key[0],
                    "year":key[1],
                    "rating": max(rating_dict[key])[0]
                }
            )
        return data

    def get_ratings_for_all_agents(self):
        for agent in self.agents:
            print(agent.name, "ratings: ", agent.ratings)

