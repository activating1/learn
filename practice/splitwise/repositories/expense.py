class ExpenseRepository:
    def __init__(self):
        self.expenses = {}

    def add_expense(self, expense: Expense):
        self.expenses[expense.id] = expense



