from models import TransferTxn
from wallet_participant import WalletParticipant
from ledger_participant import LedgerParticipant
from coordinator import TwoPhaseCoordinator

# create participants
debit_participant = WalletParticipant("DebitWalletService")
credit_participant = WalletParticipant("CreditWalletService")
ledger = LedgerParticipant()

# create wallets
debit_participant.create_wallet("A", 50000)
credit_participant.create_wallet("B", 20000)

# coordinator
coord = TwoPhaseCoordinator(debit_participant, credit_participant, ledger)

print("Initial balances:", debit_participant.wallet_db, credit_participant.wallet_db)

# normal transfer
txn = TransferTxn("A", "B", 10000)
res = coord.start_transfer(txn)
print("Result:", res)
print("Balances:", debit_participant.wallet_db, credit_participant.wallet_db)
print("Ledger:", ledger.ledger)

# simulate coordinator crash after prepare (blocking!)
coord.fail_after_prepare = True
txn2 = TransferTxn("A", "B", 5000)
res2 = coord.start_transfer(txn2)
print("Result:", res2)
print("Balances:", debit_participant.wallet_db, credit_participant.wallet_db)
print("Locks:", debit_participant.locks, credit_participant.locks)
