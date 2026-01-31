"""

Stripe Interview: Account Balance / Debt Settlement

Source: https://programhelp.net/en/vo/stripe-sde-interview-experience-guide/

Problem:
Simulate account transactions, calculate the final balance of each account,
and optimize the number of transactions needed to settle all debts.

This is similar to the "Minimum Number of Transactions to Settle Debt" problem
(LeetCode 465-style).

Part 1: Calculate final balances after all transactions
Part 2: Find minimum number of transactions to settle all debts
Part 3: Ensure auditability (track all transactions)

Key assessment points:
- Financial transaction logic modelingee3
- Data structure selection (hash map / heap)
- Balance of ideas and code hierarchy
    Transactions: [
        {"from": "A", "to": "B", "amount": 100},
        {"from": "B", "to": "A", "amount": 30}
    ]
"""
import copy
import heapq
import sys
from abc import abstractmethod

from black.trans import defaultdict
from pydantic import BaseModel


class Transaction(BaseModel):
    from_person: str
    to_person: str
    amount: float


class User(BaseModel):
    name: str
    current_balance: float = 0


class SettlementTransaction(BaseModel):
    from_person: str
    to_person: str
    amount: float


class TransactionParser:
    def parse(self, transactions):
        trn = []
        for transaction in transactions:
            transaction["from_person"] = transaction["from"]
            transaction["to_person"] = transaction["to"]
            trn.append(Transaction(**transaction))
        return trn


class SettlementStrategy:
    @abstractmethod
    def get_min_transactions(self, account_balances):
        raise NotImplementedError


class GreedySettlementStrategy(SettlementStrategy):
    def get_min_transactions(self, account_balances):
        debitors = []
        creditors = []
        settlement_transactions = []
        for name, amount in account_balances.items():
            if amount < 0:
                debitors.append((amount, name)) # debitors are already -ve, they will recieve -5
            elif amount > 0:
                creditors.append((-amount, name)) # creditors, who will effectively pay -4

        heapq.heapify(debitors)
        heapq.heapify(creditors)

        while creditors and debitors:
            credit_amount, creditor = heapq.heappop(creditors)
            debit_amount, debitor = heapq.heappop(debitors)
            max_settlement_amount = max(credit_amount, debit_amount)

            settlement_transactions.append(
                SettlementTransaction(
                    from_person=creditor,
                    to_person=debitor,
                    amount=-max_settlement_amount
                )
            )
            if credit_amount - max_settlement_amount < 0:
                heapq.heappush(creditors, (credit_amount - max_settlement_amount, creditor))
            if debit_amount - max_settlement_amount < 0:
                heapq.heappush(debitors, (debit_amount - max_settlement_amount, debitor))

        return settlement_transactions


class BackTrackStrategy(SettlementStrategy):
    def _backtrack(self, creditors, debitors, settlement_transactions, transaction_counts, curr_trans):
        if not any(creditor[0] for creditor in creditors):
            if curr_trans < transaction_counts[0][0]:
                transaction_counts[0] = (curr_trans, copy.deepcopy(settlement_transactions))
            return

        for creditor in creditors:
            if creditor[0] == 0:
                continue

            for debitor in debitors:
                if debitor[0] == 0:
                    continue
                min_transaction_value = min(creditor[0], debitor[0])

                creditor[0] -= min_transaction_value
                debitor[0] -= min_transaction_value

                curr_trans += 1
                settlement_transactions.append(
                    SettlementTransaction(
                        from_person=creditor[1],
                        to_person=debitor[1],
                        amount=min_transaction_value
                    )
                )
                self._backtrack(creditors, debitors, settlement_transactions, transaction_counts, curr_trans)
                settlement_transactions.pop()
                curr_trans -= 1
                creditor[0] += min_transaction_value
                debitor[0] += min_transaction_value





    def get_min_transactions(self, account_balances):
        debitors = []
        creditors = []
        transaction_counts = [(sys.maxsize, [])]

        for name, amount in account_balances.items():
            if amount < 0:
                debitors.append([-amount, name])  # debitors are already -ve, they will recieve -5
            elif amount > 0:
                creditors.append([amount, name])  # creditors, who will effectively pay -4

        self._backtrack(creditors, debitors, [], transaction_counts, 0)
        return transaction_counts[0][1]


class AccountSettlementService:
    def __init__(self):
        self.parser = TransactionParser()

    def get_account_balances(self, trnx):
        account_balances = defaultdict(float)
        transactions: list[Transaction] = self.parser.parse(transactions=trnx)
        for transaction in transactions:
            account_balances[transaction.from_person] -= transaction.amount
            account_balances[transaction.to_person] += transaction.amount

        return account_balances

    #(A, 40), (D, 20), (B, -30), (C, -20), (E, -10) -> (A, B, 30), (A, E, 10), (D, C, 20)
    def get_minimum_transactions(self, trnx):
        account_balances = self.get_account_balances(trnx)
        return GreedySettlementStrategy().get_min_transactions(account_balances=account_balances)




transactions = [
    {"from": "A", "to": "B", "amount": 100},
    {"from": "B", "to": "A", "amount": 30}
]
print(AccountSettlementService().get_account_balances(transactions))
print(AccountSettlementService().get_minimum_transactions(transactions))

account_balances = {"A":40, "D": 20, "B": -30, "C": -20, "E": -10}
print(BackTrackStrategy().get_min_transactions(account_balances=account_balances))
