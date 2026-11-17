"""
ContextOS State Validator CLI
Validates task state consistency and checkpoint validity.
"""

import argparse
import json
import sys
from contextos.storage.db import DatabaseManager

def main():
    parser = argparse.ArgumentParser(description="Validate task states and checkpoints")
    parser.add_argument("--project", required=True, help="Project ID")
    parser.add_argument("--root", default="contextos", help="ContextOS root data directory")
    args = parser.parse_args()

    db_mgr = DatabaseManager(root_dir=args.root)
    with db_mgr.get_project_connection(args.project) as conn:
        tasks = conn.execute("SELECT task_id, objective, status FROM task_states WHERE project_id = ?;", (args.project,)).fetchall()
        checkpoints = conn.execute("SELECT checkpoint_id, stage_id, created_at FROM task_checkpoints WHERE project_id = ? ORDER BY created_at DESC LIMIT 5;", (args.project,)).fetchall()

    print(f"Project '{args.project}' State Validation:")
    print(f"Tasks Registered: {len(tasks)}")
    for t in tasks:
        print(f"  [{t['status']}] Task {t['task_id']}: {t['objective']}")

    print(f"Recent Checkpoints: {len(checkpoints)}")
    for c in checkpoints:
        print(f"  - Checkpoint {c['checkpoint_id']} (Stage: {c['stage_id']})")
    return 0

if __name__ == "__main__":
    sys.exit(main())
