"""
ContextOS Memory Validator CLI
Checks contradiction status and database consistency for a project.
"""

import argparse
import sys
from contextos.storage.db import DatabaseManager

def main():
    parser = argparse.ArgumentParser(description="Validate project memory integrity")
    parser.add_argument("--project", required=True, help="Project ID")
    parser.add_argument("--root", default="contextos", help="ContextOS root data directory")
    args = parser.parse_args()

    db_mgr = DatabaseManager(root_dir=args.root)
    with db_mgr.get_project_connection(args.project) as conn:
        res = conn.execute("PRAGMA integrity_check;").fetchone()
        if not res or res[0] != "ok":
            print(f"Error: Database corruption detected in project {args.project}: {res}")
            return 1

        fact_count = conn.execute("SELECT COUNT(*) FROM project_facts WHERE status = 'active';").fetchone()[0]
        dec_count = conn.execute("SELECT COUNT(*) FROM decisions WHERE status = 'active';").fetchone()[0]
        superseded = conn.execute("SELECT COUNT(*) FROM project_facts WHERE status = 'superseded';").fetchone()[0]

    print(f"Project '{args.project}' Memory Integrity: OK")
    print(f"- Active Facts: {fact_count}")
    print(f"- Active Decisions: {dec_count}")
    print(f"- Superseded Historical Records: {superseded}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
