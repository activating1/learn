from .base import *


class EqualSplitStrategy(SplitStrategy):

    def process(self, amount: float, paid_by: User, users: list[User], metadata: dict[User, float] = None):
        if sum(metadata.values()) != 100:
            raise Exception("Percentage sum is not 100")

        return [
            ExpenseShare(
                user=user,
                share_percentage=metadata[user]
            ) for user in users
        ]
