"""
ContextOS Database Initialization Script
Initializes the global database and creates isolated project databases.
"""

import argparse
import sys
from pathlib import Path
from contextos.storage.db import DatabaseManager
from contextos.storage.migrations import MigrationRunner

def main():
    parser = argparse.ArgumentParser(description="Initialize ContextOS databases")
    parser.add_argument("--root", default="contextos", help="ContextOS root data directory")
    parser.add_argument("--project", default=None, help="Optional project ID to initialize")
    args = parser.parse_args()

    db_mgr = DatabaseManager(root_dir=args.root)
    runner = MigrationRunner(db_mgr)

    runner.initialize_global()
    print(f"Initialized global database in {db_mgr.global_dir}")

    if args.project:
        runner.initialize_project(args.project)
        print(f"Initialized project database for {args.project} in {db_mgr.projects_dir / args.project}")

    print("Success: All target databases initialized.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
