from pydantic import BaseModel, Field
from typing import ClassVar
from itertools import count


class User(BaseModel):
    _counter: ClassVar[count] = count(0)
    id: int = Field(default_factory=lambda: next(User._counter))

    name: str


class BalanceSheet(BaseModel):
    total_paid: float
    total_expenses: float
    balances: dict[User, float]


class Group(BaseModel):
    _counter: ClassVar[count] = count(0)
    id: int = Field(default_factory=lambda: next(Group._counter))

    name: str
    participants: list[User]
    balance_sheet: dict[User, BalanceSheet]


class ExpenseShare(BaseModel):
    user: User
    share_percentage: float


class Expense(BaseModel):
    _counter: ClassVar[count] = count(0)
    id: int = Field(default_factory=lambda: next(Expense._counter))

    name: str
    amount: float
    currency: str = "USD"
    paid_by: User
    shares: list[ExpenseShare]


class SplitStrategy(Enum):
    EQUAL_SPLIT = "Equal_Split"
    PERCENT_SPLIT = "Percent_Split"
