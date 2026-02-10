# Left Pad - Stripe Integration Interview Exercise

## Problem Statement

You have a git repository containing source files, and an `owners.csv` file that records which team owns each file.

### Part 1: Find Changed Files and Their Owners
- Compare `branch-0` with `master` to find changed files
- Look up these files in `owners.csv` to determine which team they belong to
- Print out the team information

### Part 2: Find Team with Most Changes
- Compare `branch-1` with `master`
- This time there are multiple changed files
- Find the team that has the most changes

## Constraints
- **Must use `pygit2`** to find changed files (cannot use `git diff` or shell commands)
- Keep the solution simple and readable

## Setup

1. Run the setup script to create the sample git repository:
```bash
python setup_repo.py
```

2. Run the solution:
```bash
python solution.py branch-0  # Part 1
python solution.py branch-1  # Part 2
```

## Files

- `owners.csv` - Maps file paths to team names
- `setup_repo.py` - Creates the sample git repo with branches
- `solution.py` - The solution using pygit2

## Expected Output

### Part 1 (branch-0):
```
Changed files:
  src/utils.py -> Team: Platform
```

### Part 2 (branch-1):
```
Changed files:
  src/api.py -> Team: API
  src/api_v2.py -> Team: API
  src/payments.py -> Team: Payments
  tests/test_api.py -> Team: API

Team with most changes: API (3 files)
```

