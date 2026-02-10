#!/usr/bin/env python3
"""
Setup script to create a sample git repository with branches for the exercise.
Run this once to create the test repo.
"""

import os
import shutil
import pygit2

REPO_PATH = os.path.join(os.path.dirname(__file__), "sample_repo")


def create_repo():
    # Clean up if exists
    if os.path.exists(REPO_PATH):
        shutil.rmtree(REPO_PATH)
    
    os.makedirs(REPO_PATH)
    
    # Initialize repository
    repo = pygit2.init_repository(REPO_PATH)
    
    # Create initial files on master
    files = {
        "src/api.py": "# API module\ndef get_data(): pass\n",
        "src/utils.py": "# Utils module\ndef helper(): pass\n",
        "src/payments.py": "# Payments module\ndef process(): pass\n",
        "tests/test_api.py": "# Test API\ndef test_get(): pass\n",
    }
    
    # Create directories and files
    for filepath, content in files.items():
        full_path = os.path.join(REPO_PATH, filepath)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "w") as f:
            f.write(content)
    
    # Create initial commit on master
    index = repo.index
    index.add_all()
    index.write()
    
    tree = index.write_tree()
    sig = pygit2.Signature("Test", "test@example.com")
    master_commit = repo.create_commit(
        "HEAD",
        sig, sig,
        "Initial commit",
        tree,
        []
    )
    
    # Create master branch reference
    repo.branches.create("master", repo.get(master_commit))
    
    # Create branch-0: single file change
    repo.branches.create("branch-0", repo.get(master_commit))
    repo.checkout(repo.branches["branch-0"])
    
    # Modify one file
    with open(os.path.join(REPO_PATH, "src/utils.py"), "w") as f:
        f.write("# Utils module - updated\ndef helper(): return True\n")
    
    index = repo.index
    index.add("src/utils.py")
    index.write()
    tree = index.write_tree()
    
    repo.create_commit(
        "HEAD",
        sig, sig,
        "Update utils",
        tree,
        [master_commit]
    )
    
    # Create branch-1: multiple file changes
    repo.branches.create("branch-1", repo.get(master_commit))
    repo.checkout(repo.branches["branch-1"])
    
    # Modify multiple files
    with open(os.path.join(REPO_PATH, "src/api.py"), "w") as f:
        f.write("# API module - v2\ndef get_data(): return {}\n")
    
    with open(os.path.join(REPO_PATH, "src/payments.py"), "w") as f:
        f.write("# Payments module - updated\ndef process(): return True\n")
    
    with open(os.path.join(REPO_PATH, "tests/test_api.py"), "w") as f:
        f.write("# Test API - updated\ndef test_get(): assert True\n")
    
    # Add a new file
    os.makedirs(os.path.join(REPO_PATH, "src"), exist_ok=True)
    with open(os.path.join(REPO_PATH, "src/api_v2.py"), "w") as f:
        f.write("# API v2 module\ndef get_data_v2(): return {}\n")
    
    index = repo.index
    index.add_all()
    index.write()
    tree = index.write_tree()
    
    repo.create_commit(
        "HEAD",
        sig, sig,
        "Multiple updates for branch-1",
        tree,
        [master_commit]
    )
    
    # Checkout back to master
    repo.checkout(repo.branches["master"])
    
    print(f"Repository created at: {REPO_PATH}")
    print("Branches: master, branch-0, branch-1")


if __name__ == "__main__":
    create_repo()

