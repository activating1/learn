from dataclasses import dataclass
from typing import Dict, List, Tuple

THRESHOLD = 100

@dataclass(frozen=True)
class Transfer:
    sender: str
    receiver: str
    amount: int

class Rebalancer:
    def __init__(self, threshold: int = THRESHOLD):
        self.threshold = threshold

    # -------------------------
    # PART 1: Greedy feasible solution (always works if feasible)
    # -------------------------
    def plan_greedy(self, balances: Dict[str, int]) -> List[Transfer]:
        donors, receivers = self._split(balances)

        transfers: List[Transfer] = []
        i = j = 0

        while i < len(receivers) and j < len(donors):
            r_name, need = receivers[i]
            d_name, extra = donors[j]

            amt = min(need, extra)
            transfers.append(Transfer(d_name, r_name, amt))

            receivers[i] = (r_name, need - amt)
            donors[j] = (d_name, extra - amt)

            if receivers[i][1] == 0:
                i += 1
            if donors[j][1] == 0:
                j += 1

        if i < len(receivers):
            raise ValueError("Not enough total funds to satisfy threshold for all accounts")

        return transfers

    # -------------------------
    # PART 2: Verify result (important for real-world)
    # -------------------------
    def verify(self, original: Dict[str, int], transfers: List[Transfer]) -> Tuple[bool, Dict[str, int]]:
        final_balances = dict(original)

        for t in transfers:
            if t.amount <= 0:
                return False, final_balances
            final_balances[t.sender] -= t.amount
            final_balances[t.receiver] += t.amount

        ok = all(bal >= self.threshold for bal in final_balances.values())
        return ok, final_balances

    # -------------------------
    # helper: split into donors and receivers
    # -------------------------
    def _split(self, balances: Dict[str, int]) -> Tuple[List[Tuple[str, int]], List[Tuple[str, int]]]:
        donors = []
        receivers = []

        for name, bal in balances.items():
            if bal > self.threshold:
                donors.append((name, bal - self.threshold))
            elif bal < self.threshold:
                receivers.append((name, self.threshold - bal))

        return donors, receivers


balances = {
    "AU": 80,
    "US": 140,
    "MX": 110,
    "SG": 120,
    "FR": 70
}

rb = Rebalancer(100)

transfers = rb.plan_greedy(balances)

for t in transfers:
    print(f"from: {t.sender}, to: {t.receiver}, amount: {t.amount}")

ok, final_balances = rb.verify(balances, transfers)

print("Verified:", ok)
print("Final balances:", final_balances)
