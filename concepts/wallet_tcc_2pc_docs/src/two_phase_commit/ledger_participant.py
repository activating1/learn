from models import ParticipantState

class LedgerParticipant:
    def __init__(self):
        self.ledger = []            # committed entries
        self.txn_log = {}           # txn_id -> state
        self.fail_prepare = False
        self.fail_commit = False
        self.fail_abort = False

    def prepare(self, txn_id, entry):
        print(f"[Ledger] PREPARE txn={txn_id}")

        if self.fail_prepare:
            raise Exception("[Ledger] Simulated prepare failure")

        if txn_id in self.txn_log:
            st = self.txn_log[txn_id]
            print(f"[Ledger] PREPARE idempotent state={st}")
            return st == ParticipantState.PREPARED

        self.txn_log[txn_id] = ParticipantState.PREPARED
        return True

    def commit(self, txn_id, entry):
        print(f"[Ledger] COMMIT txn={txn_id}")

        if self.fail_commit:
            raise Exception("[Ledger] Simulated commit failure")

        if self.txn_log.get(txn_id) == ParticipantState.COMMITTED:
            print("[Ledger] COMMIT idempotent already committed")
            return True

        if self.txn_log.get(txn_id) != ParticipantState.PREPARED:
            return False

        self.ledger.append(entry)
        self.txn_log[txn_id] = ParticipantState.COMMITTED
        print(f"[Ledger] committed entry={entry}")
        return True

    def abort(self, txn_id):
        print(f"[Ledger] ABORT txn={txn_id}")

        if self.fail_abort:
            raise Exception("[Ledger] Simulated abort failure")

        self.txn_log[txn_id] = ParticipantState.ABORTED
        return True
