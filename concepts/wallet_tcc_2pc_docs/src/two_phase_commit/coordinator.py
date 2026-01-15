from models import TxnStatus

class TwoPhaseCoordinator:
    def __init__(self, debit_wallet, credit_wallet, ledger):
        self.debit_wallet = debit_wallet
        self.credit_wallet = credit_wallet
        self.ledger = ledger

        self.txn_db = {}   # txn_id -> TransferTxn
        self.fail_after_prepare = False   # simulate coordinator crash

    def start_transfer(self, txn):
        print("\n=== COORDINATOR start_transfer ===")
        self.txn_db[txn.txn_id] = txn
        txn.status = TxnStatus.PREPARING

        # PHASE 1: PREPARE
        try:
            ok1 = self.debit_wallet.prepare(txn.txn_id, txn.from_wallet, -txn.amount)
            ok2 = self.credit_wallet.prepare(txn.txn_id, txn.to_wallet, +txn.amount)
            ok3 = self.ledger.prepare(txn.txn_id, {
                "txn_id": txn.txn_id,
                "from": txn.from_wallet,
                "to": txn.to_wallet,
                "amount": txn.amount
            })

            if not (ok1 and ok2 and ok3):
                txn.status = TxnStatus.ABORTING
                self._abort(txn)
                txn.status = TxnStatus.ABORTED
                return txn

            txn.status = TxnStatus.PREPARED
            print("[Coordinator] All prepared")

            # SIMULATE crash right here
            if self.fail_after_prepare:
                print("[Coordinator] CRASH after PREPARED (simulated)")
                raise Exception("Coordinator crashed after prepare")

            # PHASE 2: COMMIT
            txn.status = TxnStatus.COMMITTING
            self._commit(txn)
            txn.status = TxnStatus.COMMITTED
            return txn

        except Exception as e:
            print("[Coordinator] Exception:", e)
            txn.status = TxnStatus.UNKNOWN
            return txn

    def _commit(self, txn):
        self.debit_wallet.commit(txn.txn_id)
        self.credit_wallet.commit(txn.txn_id)
        self.ledger.commit(txn.txn_id, {
            "txn_id": txn.txn_id,
            "from": txn.from_wallet,
            "to": txn.to_wallet,
            "amount": txn.amount
        })

    def _abort(self, txn):
        self.debit_wallet.abort(txn.txn_id)
        self.credit_wallet.abort(txn.txn_id)
        self.ledger.abort(txn.txn_id)
