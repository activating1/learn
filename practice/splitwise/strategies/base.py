from ..models import *

class SplitStrategy:
    @abstractmethod
    def process(self, amount, paid_by: User, users, metadata) -> list[ExpenseShare]:

