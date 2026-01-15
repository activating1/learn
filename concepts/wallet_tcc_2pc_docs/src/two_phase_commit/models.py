from enum import Enum
import time
import uuid

class TxnStatus(Enum):
    INITIATED = "INITIATED"
    PREPARING = "PREPARING"
    PREPARED = "PREPARED"
    COMMITTING = "COMMITTING"
    COMMITTED = "COMMITTED"
    ABORTING = "ABORTING"
    ABORTED = "ABORTED"
    UNKNOWN = "UNKNOWN"

class ParticipantState(Enum):
    NONE = "NONE"
    PREPARED = "PREPARED"
    COMMITTED = "COMMITTED"
    ABORTED = "ABORTED"

class TransferTxn:
    def __init__(self, from_wallet, to_wallet, amount, txn_id=None):
        self.txn_id = txn_id or str(uuid.uuid4())
        self.from_wallet = from_wallet
        self.to_wallet = to_wallet
        self.amount = amount
        self.status = TxnStatus.INITIATED
        self.created_at = time.time()
        self.updated_at = time.time()

    def __repr__(self):
        return f"TransferTxn(txn_id={self.txn_id}, status={self.status.value})"
