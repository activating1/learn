from models import ParticipantState

class WalletParticipant:
    def __init__(self, name):
        self.name = name
        self.wallet_db = {}            # wallet_id -> balance
        self.locks = set()             # locked wallet ids
        self.txn_log = {}              # txn_id -> {state, wallet_id, delta}

        # failure switches to simulate scenarios
        self.fail_prepare = False
        self.fail_commit = False
        self.fail_abort = False

    def create_wallet(self, wallet_id, balance):
        self.wallet_db[wallet_id] = balance

    def prepare(self, txn_id, wallet_id, delta):
        print(f"[{self.name}] PREPARE called txn={txn_id} wallet={wallet_id} delta={delta}")

        if self.fail_prepare:
            raise Exception(f"[{self.name}] Simulated prepare failure")

        # idempotency: if already prepared/committed/aborted
        if txn_id in self.txn_log:
            st = self.txn_log[txn_id]["state"]
            print(f"[{self.name}] PREPARE idempotent return state={st}")
            return st == ParticipantState.PREPARED

        # lock wallet
        if wallet_id in self.locks:
            raise Exception(f"[{self.name}] Wallet locked, concurrent txn conflict")

        self.locks.add(wallet_id)

        # validate debit doesn't go negative
        if delta < 0:
            if self.wallet_db.get(wallet_id, 0) + delta < 0:
                self.locks.remove(wallet_id)
                print(f"[{self.name}] PREPARE reject insufficient funds")
                return False

        # log prepared (durable)
        self.txn_log[txn_id] = {
            "state": ParticipantState.PREPARED,
            "wallet_id": wallet_id,
            "delta": delta
        }

        print(f"[{self.name}] PREPARE success, wallet locked & logged PREPARED")
        return True

    def commit(self, txn_id):
        print(f"[{self.name}] COMMIT called txn={txn_id}")

        if self.fail_commit:
            raise Exception(f"[{self.name}] Simulated commit failure")

        if txn_id not in self.txn_log:
            print(f"[{self.name}] COMMIT: no txn found -> already aborted?")
            return False

        record = self.txn_log[txn_id]
        if record["state"] == ParticipantState.COMMITTED:
            print(f"[{self.name}] COMMIT idempotent already committed")
            return True

        if record["state"] != ParticipantState.PREPARED:
            print(f"[{self.name}] COMMIT invalid state={record['state']}")
            return False

        wallet_id = record["wallet_id"]
        delta = record["delta"]

        # apply
        self.wallet_db[wallet_id] += delta
        record["state"] = ParticipantState.COMMITTED

        # unlock
        self.locks.remove(wallet_id)
        print(f"[{self.name}] COMMIT done. balance={self.wallet_db[wallet_id]} unlocked wallet")
        return True

    def abort(self, txn_id):
        print(f"[{self.name}] ABORT called txn={txn_id}")

        if self.fail_abort:
            raise Exception(f"[{self.name}] Simulated abort failure")

        if txn_id not in self.txn_log:
            print(f"[{self.name}] ABORT: nothing to abort")
            return True

        record = self.txn_log[txn_id]
        if record["state"] == ParticipantState.ABORTED:
            print(f"[{self.name}] ABORT idempotent already aborted")
            return True

        wallet_id = record["wallet_id"]

        # release locks only
        if wallet_id in self.locks:
            self.locks.remove(wallet_id)

        record["state"] = ParticipantState.ABORTED
        print(f"[{self.name}] ABORT done unlocked wallet")
        return True
