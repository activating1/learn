from ..repositories import *
from ..models import *
from .group import *
from .user import *
from ..strategies.factory import SplitStrategyFactory
from ..strategies.base import SplitStrategy as SplitStrategyClass


class ExpenseService:
    def __init__(
            self,
            expense_repository: ExpenseRepository,
    ):
        self.expense_repository: ExpenseRepository = expense_repository

    def add_expense(self, name: str, group: Group, paid_by: User, expense_amount, split_strategy, metadata):
        strategy: SplitStrategyClass = SplitStrategyFactory.get_strategy(split_strategy)
        expense_share = strategy.process(
            amount=expense_amount,
            paid_by=paid_by,
            users=group.participants,
            metadata=metadata
        )
        self.expense_repository.add_expense(
            Expense(
                name=name,
                amount=expense_amount,
                paid_by=paid_by,
                shares=expense_share
            )
        )
