from ..repositories import *
from ..models import *
from .expense import *


class GroupService:
    def __init__(self, group_repository: GroupRepository, expense_service):
        self.group_repository = group_repository
        self.expense_service: ExpenseService = expense_service
        self.

    def create_group(self, group: Group):
        self.group_repository.add_group(group)

    def add_expense(self, name: str, group: Group, paid_by: User, expense_amount, split_strategy, metadata):
        self.expense_service.add_expense(
            name=name,
            group=group,
            paid_by=paid_by,
            expense_amount=expense_amount,
            split_strategy=split_strategy,
            metadata=metadata
        )