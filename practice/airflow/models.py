from pydantic import BaseModel


class User(BaseModel):
    id: int
    name: str


class Workflow(BaseModel):
    id: int
    name: str
    created_by: User
    is_active: bool
    schedule: str
    latest_version: WorkflowVersion


class WorkflowVersion(BaseModel):
    id: int
    name: str  # Version name
    workflow: Workflow


class Step(BaseModel):
    id: int
    workflow: Workflow
    workflow_version: WorkflowVersion
    step_definition: dict


class StepLink(BaseModel):
    workflow_version: WorkflowVersion
    from_step: Step
    to_step: Step
    created_at: datetime


# Runtime
class WorkflowRun(BaseModel):
    id: int
    workflow: Workflow
    workflow_version: WorkflowVersion
    input: dict
    output: dict
    created_at: datetime


class StepRun(BaseModel):
    id: int
    workflow_run: WorkflowRun
    input: dict
    output: dict
    status: str
    created_at: datetime
    completed_at: datetime


class StepAttempt(BaseModel):
    id: int
    attempt_number: int
    step_run: StepRun
    start_time: datetime
    end_time: datetime


"""
When do we create a new version (new WorkflowSnapshot)?

Create a new snapshot whenever anything that affects execution changes, for example:

Add/remove a step

Change step parameters (params), operator type, timeouts, retries, trigger rule, pool/queue, priority, etc.

Change the dependency graph (StepLink)

Change schedule / catchup / start/end dates / max_active_runs / default_args

Do we literally duplicate all steps and links?
Option A (recommended for v1): Full snapshot copy

Yes. Each snapshot is a complete view:

Insert new WorkflowSnapshot

Insert all StepTemplate rows for that snapshot

Insert all StepLink rows for that snapshot

Update Workflow.current_snapshot_id = new_snapshot_id

This is clean because:

Scheduler can read “the truth” from one snapshot

Old runs remain reproducible forever

Debugging is straightforward (“Run X used Snapshot 12”)

Storage cost is usually acceptable (workflow definitions are small compared to logs and run history).

How to implement the copy efficiently

Two common ways:

Re-generate from source (Git/UI/API)
Parse the workflow and bulk insert all steps/links for the new snapshot.

Copy previous snapshot + apply a diff (copy-on-write style)

INSERT new snapshot

INSERT INTO StepTemplate SELECT ... FROM old_snapshot

INSERT INTO StepLink SELECT ... FROM old_snapshot

Apply changes: update/insert/delete only the affected steps/links in the new snapshot

This is great for UI editing.

Why duplicating is the right default

Because you want this invariant:

A WorkflowRun must always execute against the exact definition it was created with.

If you didn’t snapshot (or if you “update in place”), then:

a run that started yesterday could silently change behavior today

retries might use a different definition than the first attempt

debugging becomes impossible (“which version did it run?”)
"""
