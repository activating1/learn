#!/usr/bin/env python3
"""
Stripe Left Pad Interview Exercise - Solution

Part 1: Compare branch with master, find changed files, look up owners
Part 2: Find team with most changes

Uses pygit2 (not git diff) as required.
"""

import csv
import os
import sys
from collections import Counter

import pygit2


def load_owners(owners_file: str) -> dict[str, str]:
    """Load owners.csv into a dict mapping file_path -> team."""
    owners = {}
    with open(owners_file, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            owners[row["file_path"]] = row["team"]
    return owners


def get_changed_files(repo: pygit2.Repository, branch_name: str, base_branch: str = "master") -> list[str]:
    """
    Compare branch with base_branch and return list of changed file paths.
    
    Mental Model (just 3 steps):
    ─────────────────────────────
    1. Get commits using branch name as string (like "branch-0")
    2. Get diff between the two commits
    3. Loop through diff and grab file paths
    """
    
    # Step 1: Get commits - revparse_single is like: "give me the commit for this name"
    master_commit = repo.revparse_single(base_branch)
    branch_commit = repo.revparse_single(branch_name)
    
    # Step 2: Get diff - "what changed going from master to branch?"
    diff = repo.diff(master_commit, branch_commit)
    
    # Step 3: Loop through changes, grab file paths
    #         deltas = list of file changes, each has new_file.path
    changed_files = [delta.new_file.path for delta in diff.deltas]
    # [item.new_file.path for item in repo.diff(repo[repo.branches.get("branch-1").target], repo[repo.branches.get("branch-0").target]).deltas]
    return changed_files


def find_owners_for_files(changed_files: list[str], owners: dict[str, str]) -> dict[str, str]:
    """Map each changed file to its team owner."""
    result = {}
    for file_path in changed_files:
        team = owners.get(file_path, "Unknown")
        result[file_path] = team
    return result


def find_team_with_most_changes(file_owners: dict[str, str]) -> tuple[str, int]:
    """Find the team that owns the most changed files."""
    team_counts = Counter(file_owners.values())
    if not team_counts:
        return ("None", 0)
    most_common = team_counts.most_common(1)[0]
    return most_common


def main():
    # if len(sys.argv) < 2:
    #     print("Usage: python solution.py <branch-name>")
    #     print("Example: python solution.py branch-0")
    #     sys.exit(1)
    
    branch_name = "branch-0"
    
    # Paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo_path = os.path.join(script_dir, "sample_repo")
    owners_file = os.path.join(script_dir, "owners.csv")
    
    # Check if repo exists
    if not os.path.exists(repo_path):
        print("Error: sample_repo not found. Run setup_repo.py first.")
        sys.exit(1)
    
    # Load owners
    owners = load_owners(owners_file)
    
    # Open repo
    repo = pygit2.Repository(repo_path)
    
    # Get changed files
    changed_files = get_changed_files(repo, branch_name)
    
    # Find owners for changed files
    file_owners = find_owners_for_files(changed_files, owners)
    
    # Print results
    print("Changed files:")
    for file_path, team in sorted(file_owners.items()):
        print(f"  {file_path} -> Team: {team}")
    
    # Part 2: Find team with most changes (useful for branch-1)
    if len(changed_files) > 1:
        team, count = find_team_with_most_changes(file_owners)
        print(f"\nTeam with most changes: {team} ({count} files)")


if __name__ == "__main__":
    main()

