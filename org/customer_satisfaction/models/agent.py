from datetime import datetime

from pydantic import BaseModel
from .user import User


class Rating(BaseModel):
    user: User
    rating: int
    rated_at: datetime = datetime.now()


class Agent(BaseModel):
    id: int
    name: str
    ratings: list[Rating] = []
    last_rated_time: datetime = None

    @property
    def average_rating(self):
        rating_values = [rating.rating for rating in self.ratings]
        return sum(rating_values)/len(rating_values)

    def get_average_rating_for_a_month(self, month, year):
        final_ratings = []
        for rating in self.ratings:
            if rating.rated_at.month == month and rating.rated_at.year == year:
                final_ratings.append(rating.rating)
        if len(final_ratings) == 0:
            return 0
        return sum(final_ratings)/len(final_ratings)