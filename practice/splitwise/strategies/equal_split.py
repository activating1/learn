from .base import *


class EqualSplitStrategy(SplitStrategy):

    def process(self, amount: float, paid_by: User, users: list[User], metadata: dict = None):
        return [
            ExpenseShare(
                user=user,
                share_percentage=(amount/len(users))*100
            ) for user in users
        ]
