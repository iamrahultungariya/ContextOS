"""
ContextOS Backup Manager CLI
Triggers transactional SQLite backups and validates integrity.
"""

import argparse
import sys
from pathlib import Path
from contextos.storage.backup import BackupManager
from contextos.storage.db import DatabaseManager

def main():
    parser = argparse.ArgumentParser(description="Create and verify ContextOS database backups")
    parser.add_argument("--project", default=None, help="Project ID to back up")
    parser.add_argument("--global-db", action="store_true", help="Back up global database")
    parser.add_argument("--verify", default=None, help="Path to backup file to verify")
    parser.add_argument("--root", default="contextos", help="ContextOS root data directory")
    args = parser.parse_args()

    db_mgr = DatabaseManager(root_dir=args.root)
    backup_mgr = BackupManager(db_mgr)

    if args.verify:
        p = Path(args.verify)
        if backup_mgr.verify_backup_integrity(p):
            print(f"Backup file {p} is VALID and uncorrupted.")
            return 0
        else:
            print(f"Backup file {p} is CORRUPT or invalid.")
            return 1

    if args.project:
        dest = backup_mgr.backup_project(args.project)
        print(f"Created backup for project '{args.project}' at: {dest}")
        return 0

    if args.global_db:
        dest = backup_mgr.backup_global()
        print(f"Created backup for global database at: {dest}")
        return 0

    parser.print_help()
    return 0

if __name__ == "__main__":
    sys.exit(main())
