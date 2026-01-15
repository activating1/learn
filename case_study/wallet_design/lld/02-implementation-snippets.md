# LLD: Implementation Snippets

## 🎯 Overview

This document provides production-ready code snippets for key components of the digital wallet system.

---

## 1️⃣ Event Store Implementation

### Local Event Log with Memory Mapping

```python
import os
import mmap
import struct
import threading
from typing import Iterator, Optional, Callable
from dataclasses import dataclass
from datetime import datetime


class LocalEventLog:
    """
    High-performance local event log using memory-mapped files.
    
    Features:
    - Append-only writes (sequential I/O)
    - Memory-mapped reads (zero-copy)
    - Automatic segment rotation
    - CRC checksums for integrity
    """
    
    SEGMENT_SIZE = 1024 * 1024 * 100  # 100MB per segment
    HEADER_SIZE = 64
    
    def __init__(self, log_dir: str, segment_size: int = None):
        self.log_dir = log_dir
        self.segment_size = segment_size or self.SEGMENT_SIZE
        self.current_segment = 0
        self.current_file = None
        self.current_mmap = None
        self.write_offset = 0
        self.global_sequence = 0
        self._write_lock = threading.Lock()
        
        os.makedirs(log_dir, exist_ok=True)
        self._load_or_create_segment()
    
    def _segment_path(self, segment_id: int) -> str:
        return os.path.join(self.log_dir, f"events_{segment_id:08d}.log")
    
    def _load_or_create_segment(self):
        """Load existing segment or create new one."""
        path = self._segment_path(self.current_segment)
        
        if os.path.exists(path):
            self.current_file = open(path, 'r+b')
            self.current_file.seek(0, 2)  # End of file
            self.write_offset = self.current_file.tell()
            
            # Read global sequence from last event
            if self.write_offset > self.HEADER_SIZE:
                self._recover_sequence()
        else:
            self.current_file = open(path, 'w+b')
            self._write_header()
            self.write_offset = self.HEADER_SIZE
    
    def _write_header(self):
        """Write segment header."""
        header = struct.pack(
            ">8sQQQ32s",
            b"EVTLOG01",           # Magic
            self.current_segment,   # Segment ID
            0,                      # First sequence (filled later)
            0,                      # Reserved
            b"\x00" * 32            # Padding
        )
        self.current_file.write(header)
        self.current_file.flush()
    
    def _recover_sequence(self):
        """Recover global sequence from existing events."""
        # Read backwards to find last event
        self.current_file.seek(self.HEADER_SIZE)
        while self.current_file.tell() < self.write_offset:
            pos = self.current_file.tell()
            length_bytes = self.current_file.read(4)
            if len(length_bytes) < 4:
                break
            length = struct.unpack(">I", length_bytes)[0]
            
            # Read sequence
            seq_bytes = self.current_file.read(8)
            self.global_sequence = struct.unpack(">Q", seq_bytes)[0]
            
            # Skip to next event
            self.current_file.seek(pos + 4 + length)
        
        print(f"Recovered sequence: {self.global_sequence}")
    
    def append(self, event: 'Event') -> int:
        """
        Append event to log.
        
        Returns: Global sequence number
        """
        with self._write_lock:
            self.global_sequence += 1
            event.global_sequence = self.global_sequence
            
            # Serialize event
            event_bytes = EventLogFormat.serialize_event(event)
            
            # Check if need to rotate segment
            if self.write_offset + len(event_bytes) > self.segment_size:
                self._rotate_segment()
            
            # Write event
            self.current_file.write(event_bytes)
            self.current_file.flush()
            os.fsync(self.current_file.fileno())  # Durability
            
            self.write_offset += len(event_bytes)
            
            return self.global_sequence
    
    def _rotate_segment(self):
        """Create new segment file."""
        self.current_file.close()
        self.current_segment += 1
        self._load_or_create_segment()
    
    def read_from(self, from_sequence: int) -> Iterator['Event']:
        """Read events starting from sequence number."""
        for segment_id in range(self.current_segment + 1):
            path = self._segment_path(segment_id)
            if not os.path.exists(path):
                continue
            
            with open(path, 'rb') as f:
                mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
                try:
                    offset = self.HEADER_SIZE
                    while offset < len(mm):
                        # Read length
                        if offset + 4 > len(mm):
                            break
                        length = struct.unpack(">I", mm[offset:offset+4])[0]
                        
                        if offset + 4 + length > len(mm):
                            break
                        
                        # Read event
                        event_bytes = mm[offset:offset + 4 + length]
                        event = EventLogFormat.deserialize_event(event_bytes)
                        
                        if event.global_sequence >= from_sequence:
                            yield event
                        
                        offset += 4 + length
                finally:
                    mm.close()
    
    def replay_to_state(self, state_machine: 'StateMachine', 
                        from_sequence: int = 0) -> int:
        """Replay events to rebuild state machine."""
        count = 0
        for event in self.read_from(from_sequence):
            state_machine.apply_event(event)
            count += 1
        return count
```

---

## 2️⃣ Raft Consensus Implementation

### Raft Node Core

```python
import time
import random
import threading
from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Callable
from collections import deque


class RaftRole(Enum):
    FOLLOWER = "FOLLOWER"
    CANDIDATE = "CANDIDATE"
    LEADER = "LEADER"


@dataclass
class LogEntry:
    """Entry in Raft log."""
    term: int
    index: int
    command: dict
    committed: bool = False


@dataclass
class RaftState:
    """Persistent Raft state."""
    current_term: int = 0
    voted_for: Optional[str] = None
    log: List[LogEntry] = field(default_factory=list)
    commit_index: int = 0
    last_applied: int = 0


class RaftNode:
    """
    Raft consensus node implementation.
    
    Handles leader election, log replication, and commitment.
    """
    
    HEARTBEAT_INTERVAL = 0.15  # 150ms
    ELECTION_TIMEOUT_MIN = 0.3  # 300ms
    ELECTION_TIMEOUT_MAX = 0.5  # 500ms
    
    def __init__(self, node_id: str, peers: List[str], 
                 state_machine: 'StateMachine',
                 rpc_client: 'RaftRPCClient'):
        self.node_id = node_id
        self.peers = peers
        self.state_machine = state_machine
        self.rpc_client = rpc_client
        
        # Raft state
        self.state = RaftState()
        self.role = RaftRole.FOLLOWER
        self.leader_id = None
        
        # Leader state (volatile)
        self.next_index: Dict[str, int] = {}
        self.match_index: Dict[str, int] = {}
        
        # Timing
        self.last_heartbeat = time.time()
        self.election_timeout = self._random_election_timeout()
        
        # Callbacks
        self.on_commit: Optional[Callable[[LogEntry], None]] = None
        
        # Locks
        self._state_lock = threading.RLock()
        
        # Threads
        self._running = False
        self._election_thread = None
        self._heartbeat_thread = None
    
    def _random_election_timeout(self) -> float:
        return random.uniform(self.ELECTION_TIMEOUT_MIN, self.ELECTION_TIMEOUT_MAX)
    
    def start(self):
        """Start Raft node."""
        self._running = True
        self._election_thread = threading.Thread(target=self._election_loop)
        self._election_thread.start()
    
    def stop(self):
        """Stop Raft node."""
        self._running = False
        if self._election_thread:
            self._election_thread.join()
        if self._heartbeat_thread:
            self._heartbeat_thread.join()
    
    # ===== LEADER ELECTION =====
    
    def _election_loop(self):
        """Background thread for election timeout."""
        while self._running:
            time.sleep(0.05)  # Check every 50ms
            
            with self._state_lock:
                if self.role == RaftRole.LEADER:
                    continue
                
                elapsed = time.time() - self.last_heartbeat
                if elapsed > self.election_timeout:
                    self._start_election()
    
    def _start_election(self):
        """Start leader election."""
        with self._state_lock:
            self.state.current_term += 1
            self.role = RaftRole.CANDIDATE
            self.state.voted_for = self.node_id
            self.election_timeout = self._random_election_timeout()
            
            print(f"[{self.node_id}] Starting election for term {self.state.current_term}")
        
        votes_received = 1  # Vote for self
        votes_needed = (len(self.peers) + 1) // 2 + 1
        
        # Request votes from peers
        for peer in self.peers:
            last_log_index = len(self.state.log) - 1 if self.state.log else -1
            last_log_term = self.state.log[-1].term if self.state.log else 0
            
            try:
                response = self.rpc_client.request_vote(
                    peer,
                    term=self.state.current_term,
                    candidate_id=self.node_id,
                    last_log_index=last_log_index,
                    last_log_term=last_log_term
                )
                
                if response.vote_granted:
                    votes_received += 1
                elif response.term > self.state.current_term:
                    self._become_follower(response.term)
                    return
            except Exception as e:
                print(f"[{self.node_id}] Vote request to {peer} failed: {e}")
        
        # Check if won election
        if votes_received >= votes_needed:
            self._become_leader()
    
    def _become_leader(self):
        """Transition to leader role."""
        with self._state_lock:
            print(f"[{self.node_id}] Became LEADER for term {self.state.current_term}")
            self.role = RaftRole.LEADER
            self.leader_id = self.node_id
            
            # Initialize leader state
            next_idx = len(self.state.log)
            for peer in self.peers:
                self.next_index[peer] = next_idx
                self.match_index[peer] = 0
        
        # Start heartbeat thread
        self._heartbeat_thread = threading.Thread(target=self._heartbeat_loop)
        self._heartbeat_thread.start()
    
    def _become_follower(self, term: int):
        """Transition to follower role."""
        with self._state_lock:
            self.state.current_term = term
            self.role = RaftRole.FOLLOWER
            self.state.voted_for = None
            self.last_heartbeat = time.time()
    
    # ===== LOG REPLICATION =====
    
    def _heartbeat_loop(self):
        """Send periodic heartbeats as leader."""
        while self._running and self.role == RaftRole.LEADER:
            self._send_append_entries()
            time.sleep(self.HEARTBEAT_INTERVAL)
    
    def _send_append_entries(self):
        """Send AppendEntries RPC to all peers."""
        for peer in self.peers:
            threading.Thread(
                target=self._replicate_to_peer,
                args=(peer,)
            ).start()
    
    def _replicate_to_peer(self, peer: str):
        """Replicate log entries to a single peer."""
        with self._state_lock:
            if self.role != RaftRole.LEADER:
                return
            
            next_idx = self.next_index.get(peer, 0)
            prev_log_index = next_idx - 1
            prev_log_term = self.state.log[prev_log_index].term if prev_log_index >= 0 and self.state.log else 0
            
            entries = self.state.log[next_idx:] if next_idx < len(self.state.log) else []
        
        try:
            response = self.rpc_client.append_entries(
                peer,
                term=self.state.current_term,
                leader_id=self.node_id,
                prev_log_index=prev_log_index,
                prev_log_term=prev_log_term,
                entries=entries,
                leader_commit=self.state.commit_index
            )
            
            with self._state_lock:
                if response.success:
                    self.next_index[peer] = next_idx + len(entries)
                    self.match_index[peer] = next_idx + len(entries) - 1
                    self._maybe_commit()
                elif response.term > self.state.current_term:
                    self._become_follower(response.term)
                else:
                    # Decrement next_index and retry
                    self.next_index[peer] = max(0, next_idx - 1)
        except Exception as e:
            print(f"[{self.node_id}] AppendEntries to {peer} failed: {e}")
    
    def _maybe_commit(self):
        """Check if we can commit more entries."""
        for n in range(self.state.commit_index + 1, len(self.state.log)):
            if self.state.log[n].term != self.state.current_term:
                continue
            
            # Count replications
            replicated = 1  # Self
            for peer in self.peers:
                if self.match_index.get(peer, 0) >= n:
                    replicated += 1
            
            # Majority replicated?
            if replicated > (len(self.peers) + 1) // 2:
                self.state.commit_index = n
                self._apply_committed()
    
    def _apply_committed(self):
        """Apply committed entries to state machine."""
        while self.state.last_applied < self.state.commit_index:
            self.state.last_applied += 1
            entry = self.state.log[self.state.last_applied]
            entry.committed = True
            
            # Apply to state machine
            self.state_machine.apply_command(entry.command)
            
            # Notify callback
            if self.on_commit:
                self.on_commit(entry)
    
    # ===== CLIENT INTERFACE =====
    
    def submit_command(self, command: dict) -> Optional[int]:
        """
        Submit command to Raft cluster.
        
        Returns: Log index if leader, None if not leader
        """
        with self._state_lock:
            if self.role != RaftRole.LEADER:
                return None
            
            entry = LogEntry(
                term=self.state.current_term,
                index=len(self.state.log),
                command=command
            )
            self.state.log.append(entry)
            
            return entry.index
    
    # ===== RPC HANDLERS =====
    
    def handle_request_vote(self, term: int, candidate_id: str,
                            last_log_index: int, last_log_term: int) -> dict:
        """Handle RequestVote RPC."""
        with self._state_lock:
            if term < self.state.current_term:
                return {'term': self.state.current_term, 'vote_granted': False}
            
            if term > self.state.current_term:
                self._become_follower(term)
            
            # Check if can vote
            can_vote = (
                self.state.voted_for is None or 
                self.state.voted_for == candidate_id
            )
            
            # Check log is at least as up-to-date
            my_last_term = self.state.log[-1].term if self.state.log else 0
            my_last_index = len(self.state.log) - 1
            
            log_ok = (
                last_log_term > my_last_term or
                (last_log_term == my_last_term and last_log_index >= my_last_index)
            )
            
            if can_vote and log_ok:
                self.state.voted_for = candidate_id
                self.last_heartbeat = time.time()
                return {'term': self.state.current_term, 'vote_granted': True}
            
            return {'term': self.state.current_term, 'vote_granted': False}
    
    def handle_append_entries(self, term: int, leader_id: str,
                              prev_log_index: int, prev_log_term: int,
                              entries: List[LogEntry], leader_commit: int) -> dict:
        """Handle AppendEntries RPC."""
        with self._state_lock:
            if term < self.state.current_term:
                return {'term': self.state.current_term, 'success': False}
            
            if term > self.state.current_term:
                self._become_follower(term)
            
            self.last_heartbeat = time.time()
            self.leader_id = leader_id
            
            # Check log consistency
            if prev_log_index >= 0:
                if prev_log_index >= len(self.state.log):
                    return {'term': self.state.current_term, 'success': False}
                if self.state.log[prev_log_index].term != prev_log_term:
                    # Delete conflicting entries
                    self.state.log = self.state.log[:prev_log_index]
                    return {'term': self.state.current_term, 'success': False}
            
            # Append new entries
            for i, entry in enumerate(entries):
                idx = prev_log_index + 1 + i
                if idx < len(self.state.log):
                    if self.state.log[idx].term != entry.term:
                        self.state.log = self.state.log[:idx]
                        self.state.log.append(entry)
                else:
                    self.state.log.append(entry)
            
            # Update commit index
            if leader_commit > self.state.commit_index:
                self.state.commit_index = min(
                    leader_commit,
                    len(self.state.log) - 1 if self.state.log else 0
                )
                self._apply_committed()
            
            return {'term': self.state.current_term, 'success': True}
```

---

## 3️⃣ Saga Coordinator Implementation

### Transfer Saga Orchestrator

```python
import asyncio
from dataclasses import dataclass
from typing import Dict, Optional
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class SagaOrchestrator:
    """
    Orchestrates distributed transactions using Saga pattern.
    
    Features:
    - Automatic compensation on failure
    - Idempotent operations
    - Recovery from coordinator failures
    - Push-based status updates
    """
    
    def __init__(self, saga_store: 'SagaStore',
                 partition_clients: Dict[int, 'RaftClient'],
                 callback_registry: 'CallbackRegistry'):
        self.saga_store = saga_store
        self.partitions = partition_clients
        self.callbacks = callback_registry
        self._recovery_task = None
    
    async def start(self):
        """Start orchestrator with recovery."""
        self._recovery_task = asyncio.create_task(self._recover_incomplete_sagas())
    
    async def stop(self):
        """Stop orchestrator."""
        if self._recovery_task:
            self._recovery_task.cancel()
    
    async def execute_transfer(self, request: 'TransferRequest') -> 'TransferResult':
        """
        Execute transfer as a saga.
        
        Returns result when saga completes (success or compensated).
        """
        # Determine partitions
        from_partition = self._get_partition(request.from_account)
        to_partition = self._get_partition(request.to_account)
        
        # Check idempotency
        existing_saga = await self.saga_store.get(request.transaction_id)
        if existing_saga and existing_saga.status == SagaStatus.COMPLETED:
            return TransferResult.already_completed(existing_saga)
        
        # Create saga
        saga = TransferSaga.create_transfer_saga(
            txn_id=str(request.transaction_id),
            from_acc=request.from_account,
            to_acc=request.to_account,
            amount=request.amount_cents,
            from_part=from_partition,
            to_part=to_partition
        )
        
        await self.saga_store.save(saga)
        logger.info(f"Started saga {saga.saga_id}")
        
        try:
            # Step 1: Debit source account
            await self._execute_step(saga, 0)
            
            # Step 2: Credit destination account
            await self._execute_step(saga, 1)
            
            # Mark complete
            saga.status = SagaStatus.COMPLETED
            saga.completed_at = datetime.utcnow()
            await self.saga_store.save(saga)
            
            logger.info(f"Saga {saga.saga_id} completed successfully")
            return TransferResult.success(saga)
            
        except SagaStepError as e:
            logger.error(f"Saga {saga.saga_id} step failed: {e}")
            await self._compensate(saga, str(e))
            return TransferResult.compensated(saga, str(e))
    
    async def _execute_step(self, saga: TransferSaga, step_index: int):
        """Execute a single saga step."""
        step = saga.steps[step_index]
        
        # Skip if already completed (recovery case)
        if step.status == "COMPLETED":
            return
        
        # Update step status
        step.status = "EXECUTING"
        saga.status = SagaStatus(f"STEP_{step_index + 1}_PENDING")
        await self.saga_store.save(saga)
        
        # Get partition client
        client = self.partitions[step.partition]
        
        # Build command
        command = {
            'type': step.action_type,
            'account_id': step.account_id,
            'amount': step.amount,
            'saga_id': saga.saga_id,
            'step_id': step.step_id
        }
        
        # Register callback for push notification
        result_future = asyncio.Future()
        self.callbacks.register(step.step_id, result_future)
        
        try:
            # Submit command to Raft
            log_index = await client.submit_command(command)
            
            if log_index is None:
                raise SagaStepError("Not leader, cannot submit command")
            
            # Wait for commit notification (push from state machine)
            result = await asyncio.wait_for(result_future, timeout=30.0)
            
            if not result.success:
                raise SagaStepError(result.error)
            
            # Update step status
            step.status = "COMPLETED"
            step.event_id = result.event_id
            step.executed_at = datetime.utcnow()
            saga.status = SagaStatus(f"STEP_{step_index + 1}_COMPLETED")
            await self.saga_store.save(saga)
            
        except asyncio.TimeoutError:
            step.status = "TIMEOUT"
            raise SagaStepError(f"Step {step.step_id} timed out")
        finally:
            self.callbacks.unregister(step.step_id)
    
    async def _compensate(self, saga: TransferSaga, error: str):
        """Execute compensating actions for failed saga."""
        saga.status = SagaStatus.COMPENSATING
        saga.error = error
        await self.saga_store.save(saga)
        
        # Compensate in reverse order
        for i in range(len(saga.steps) - 1, -1, -1):
            step = saga.steps[i]
            
            if step.status != "COMPLETED":
                continue  # Nothing to compensate
            
            await self._execute_compensation(saga, step)
        
        saga.status = SagaStatus.COMPENSATED
        await self.saga_store.save(saga)
    
    async def _execute_compensation(self, saga: TransferSaga, step: SagaStep):
        """Execute compensation for a single step."""
        client = self.partitions[step.partition]
        
        # Reverse the action
        reverse_type = "CREDIT" if step.action_type == "DEBIT" else "DEBIT"
        
        command = {
            'type': reverse_type,
            'account_id': step.account_id,
            'amount': step.amount,
            'saga_id': saga.saga_id,
            'step_id': f"{step.step_id}_compensation",
            'is_compensation': True,
            'original_step_id': step.step_id
        }
        
        # Retry until success (compensation must succeed)
        max_retries = 10
        for attempt in range(max_retries):
            try:
                result_future = asyncio.Future()
                self.callbacks.register(command['step_id'], result_future)
                
                log_index = await client.submit_command(command)
                if log_index is not None:
                    result = await asyncio.wait_for(result_future, timeout=30.0)
                    if result.success:
                        step.status = "COMPENSATED"
                        step.compensated_at = datetime.utcnow()
                        return
            except Exception as e:
                logger.error(f"Compensation attempt {attempt + 1} failed: {e}")
                await asyncio.sleep(2 ** attempt)  # Exponential backoff
            finally:
                self.callbacks.unregister(command['step_id'])
        
        # Critical: compensation failed
        logger.critical(f"COMPENSATION FAILED for step {step.step_id}")
        raise CompensationFailedError(step.step_id)
    
    async def _recover_incomplete_sagas(self):
        """Recover incomplete sagas on startup."""
        incomplete = await self.saga_store.get_incomplete()
        
        for saga in incomplete:
            logger.info(f"Recovering saga {saga.saga_id} in state {saga.status}")
            
            try:
                if saga.status in [SagaStatus.COMPENSATING, SagaStatus.CREATED]:
                    # Need to compensate
                    await self._compensate(saga, "Recovery - incomplete saga")
                elif saga.status.name.endswith("_PENDING"):
                    # Resume from current step
                    step_num = int(saga.status.name.split("_")[1]) - 1
                    for i in range(step_num, len(saga.steps)):
                        await self._execute_step(saga, i)
                    saga.status = SagaStatus.COMPLETED
                    await self.saga_store.save(saga)
            except Exception as e:
                logger.error(f"Recovery failed for saga {saga.saga_id}: {e}")
    
    def _get_partition(self, account_id: str) -> int:
        """Hash account to partition number."""
        return hash(account_id) % len(self.partitions)
```

---

## 4️⃣ Command Handler with Validation

### Partition Command Handler

```python
from dataclasses import dataclass
from typing import Optional, Tuple
from decimal import Decimal


@dataclass
class CommandResult:
    """Result of command execution."""
    success: bool
    event_id: Optional[str] = None
    error: Optional[str] = None
    new_balance: Optional[int] = None


class PartitionCommandHandler:
    """
    Handles commands for a single partition.
    
    Validates commands against state and produces events.
    """
    
    def __init__(self, state_machine: 'StateMachine', 
                 event_log: 'LocalEventLog',
                 raft_node: 'RaftNode'):
        self.state = state_machine
        self.event_log = event_log
        self.raft = raft_node
        
        # Wire up Raft commit callback
        self.raft.on_commit = self._on_commit
        
        # Pending commands waiting for commit
        self._pending_callbacks: Dict[int, asyncio.Future] = {}
    
    async def handle_command(self, command: dict) -> CommandResult:
        """
        Process a command.
        
        1. Validate against current state
        2. Submit to Raft
        3. Wait for commit
        4. Return result
        """
        cmd_type = command.get('type')
        
        if cmd_type == 'DEBIT':
            return await self._handle_debit(command)
        elif cmd_type == 'CREDIT':
            return await self._handle_credit(command)
        else:
            return CommandResult(success=False, error=f"Unknown command type: {cmd_type}")
    
    async def _handle_debit(self, command: dict) -> CommandResult:
        """Handle debit command."""
        account_id = command['account_id']
        amount = command['amount']
        saga_id = command.get('saga_id')
        step_id = command.get('step_id')
        
        # Idempotency check
        if step_id and self.state.is_processed(step_id):
            return CommandResult(
                success=True, 
                error="Already processed (idempotent)"
            )
        
        # Validate balance
        current_balance = self.state.get_balance(account_id)
        if current_balance < amount:
            return CommandResult(
                success=False,
                error=f"Insufficient funds: {current_balance} < {amount}"
            )
        
        # Create event
        event = FundsDebitedEvent.create(
            account_id=account_id,
            amount=amount,
            transaction_id=step_id,
            destination_account=command.get('destination_account', ''),
            saga_id=saga_id
        )
        
        # Submit to Raft
        raft_command = {
            'event': event.to_dict(),
            'step_id': step_id
        }
        
        log_index = self.raft.submit_command(raft_command)
        if log_index is None:
            return CommandResult(
                success=False,
                error="Not leader"
            )
        
        # Wait for commit
        result = await self._wait_for_commit(log_index)
        
        return CommandResult(
            success=True,
            event_id=event.event_id,
            new_balance=self.state.get_balance(account_id)
        )
    
    async def _handle_credit(self, command: dict) -> CommandResult:
        """Handle credit command."""
        account_id = command['account_id']
        amount = command['amount']
        saga_id = command.get('saga_id')
        step_id = command.get('step_id')
        
        # Idempotency check
        if step_id and self.state.is_processed(step_id):
            return CommandResult(
                success=True,
                error="Already processed (idempotent)"
            )
        
        # Create event (credit always succeeds if account exists)
        if not self.state.account_exists(account_id):
            return CommandResult(
                success=False,
                error=f"Account {account_id} not found"
            )
        
        event = FundsCreditedEvent.create(
            account_id=account_id,
            amount=amount,
            transaction_id=step_id,
            source_account=command.get('source_account', ''),
            saga_id=saga_id
        )
        
        # Submit to Raft
        raft_command = {
            'event': event.to_dict(),
            'step_id': step_id
        }
        
        log_index = self.raft.submit_command(raft_command)
        if log_index is None:
            return CommandResult(
                success=False,
                error="Not leader"
            )
        
        # Wait for commit
        result = await self._wait_for_commit(log_index)
        
        return CommandResult(
            success=True,
            event_id=event.event_id,
            new_balance=self.state.get_balance(account_id)
        )
    
    async def _wait_for_commit(self, log_index: int) -> bool:
        """Wait for log entry to be committed."""
        future = asyncio.Future()
        self._pending_callbacks[log_index] = future
        
        try:
            await asyncio.wait_for(future, timeout=30.0)
            return True
        except asyncio.TimeoutError:
            return False
        finally:
            self._pending_callbacks.pop(log_index, None)
    
    def _on_commit(self, entry: 'LogEntry'):
        """Called when Raft commits an entry."""
        # Extract and store event
        event_data = entry.command.get('event')
        if event_data:
            event = Event.from_dict(event_data)
            self.event_log.append(event)
            self.state.apply_event(event)
        
        # Notify waiting futures
        future = self._pending_callbacks.get(entry.index)
        if future and not future.done():
            future.set_result(True)
```

---

## 5️⃣ API Layer Implementation

### FastAPI Endpoints

```python
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field, validator
from typing import Optional
from decimal import Decimal
import uuid

app = FastAPI(title="Digital Wallet API")
security = HTTPBearer()


class TransferRequestDTO(BaseModel):
    """API request for balance transfer."""
    from_account: str = Field(..., min_length=1, max_length=64)
    to_account: str = Field(..., min_length=1, max_length=64)
    amount: str = Field(..., description="Amount as string, e.g., '100.00'")
    currency: str = Field(default="USD", min_length=3, max_length=3)
    transaction_id: uuid.UUID
    
    @validator('amount')
    def validate_amount(cls, v):
        try:
            amount = Decimal(v)
            if amount <= 0:
                raise ValueError("Amount must be positive")
            if amount.as_tuple().exponent < -2:
                raise ValueError("Maximum 2 decimal places")
            return v
        except Exception as e:
            raise ValueError(f"Invalid amount: {e}")
    
    @validator('from_account')
    def validate_not_same(cls, v, values):
        if 'to_account' in values and v == values['to_account']:
            raise ValueError("Cannot transfer to same account")
        return v


class TransferResponseDTO(BaseModel):
    """API response for balance transfer."""
    status: str
    transaction_id: str
    transferred_amount: str
    currency: str
    timestamp: str
    from_balance: Optional[str] = None
    to_balance: Optional[str] = None
    error: Optional[str] = None


@app.post("/v1/wallet/balance_transfer", response_model=TransferResponseDTO)
async def balance_transfer(
    request: TransferRequestDTO,
    saga_orchestrator: SagaOrchestrator = Depends(get_saga_orchestrator),
    rate_limiter: RateLimiter = Depends(get_rate_limiter),
    user: User = Depends(get_current_user)
):
    """
    Transfer balance between two wallets.
    
    - **from_account**: Source wallet ID (must be owned by authenticated user)
    - **to_account**: Destination wallet ID
    - **amount**: Transfer amount as string (e.g., "100.00")
    - **currency**: ISO 4217 currency code
    - **transaction_id**: Client-provided UUID for idempotency
    """
    # Rate limiting
    if not await rate_limiter.allow(user.id, "transfer"):
        raise HTTPException(
            status_code=429,
            detail={"error_code": "RATE_LIMITED", "message": "Too many requests"}
        )
    
    # Authorization: user must own source account
    if request.from_account not in user.owned_accounts:
        raise HTTPException(
            status_code=403,
            detail={
                "error_code": "UNAUTHORIZED",
                "message": "Cannot transfer from account you don't own"
            }
        )
    
    # Execute transfer saga
    try:
        result = await saga_orchestrator.execute_transfer(request)
        
        if result.status == "success":
            return TransferResponseDTO(
                status="success",
                transaction_id=str(request.transaction_id),
                transferred_amount=request.amount,
                currency=request.currency,
                timestamp=result.completed_at.isoformat(),
                from_balance=cents_to_string(result.from_balance),
                to_balance=cents_to_string(result.to_balance)
            )
        elif result.status == "compensated":
            raise HTTPException(
                status_code=400,
                detail={
                    "error_code": "TRANSFER_FAILED",
                    "message": result.error,
                    "transaction_id": str(request.transaction_id)
                }
            )
        else:
            raise HTTPException(
                status_code=500,
                detail={
                    "error_code": "INTERNAL_ERROR",
                    "message": "Unexpected result status"
                }
            )
            
    except InsufficientFundsError as e:
        raise HTTPException(
            status_code=422,
            detail={
                "error_code": "INSUFFICIENT_FUNDS",
                "message": str(e),
                "transaction_id": str(request.transaction_id)
            }
        )
    except AccountNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail={
                "error_code": "ACCOUNT_NOT_FOUND",
                "message": str(e),
                "transaction_id": str(request.transaction_id)
            }
        )


def cents_to_string(cents: int) -> str:
    """Convert cents to dollar string."""
    return f"{cents / 100:.2f}"


# Health check
@app.get("/health")
async def health_check(
    saga_store: SagaStore = Depends(get_saga_store),
    partition_clients: Dict = Depends(get_partition_clients)
):
    """Health check endpoint."""
    # Check saga store
    saga_healthy = await saga_store.ping()
    
    # Check partitions
    partition_health = {}
    for partition_id, client in partition_clients.items():
        partition_health[partition_id] = await client.health_check()
    
    all_healthy = saga_healthy and all(partition_health.values())
    
    return {
        "status": "healthy" if all_healthy else "degraded",
        "saga_store": saga_healthy,
        "partitions": partition_health
    }
```

---

## 📊 Summary

This LLD document covered:

1. **Event Store** - Memory-mapped local event log for high performance
2. **Raft Consensus** - Leader election and log replication
3. **Saga Orchestrator** - Distributed transaction coordination
4. **Command Handler** - Validation and event production
5. **API Layer** - FastAPI endpoints with proper error handling

---

## 📚 Back to Main Documentation

→ **[README](../README.md)**
→ **[Final Architecture](../hld/05-final-architecture.md)**

