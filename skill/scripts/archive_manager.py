"""
ContextOS Archive Manager CLI
Verifies integrity and inspects raw JSONL event archives.
"""

import argparse
import sys
from contextos.storage.db import DatabaseManager
from contextos.storage.jsonl_archive import JSONLArchive

def main():
    parser = argparse.ArgumentParser(description="Manage and verify ContextOS conversation archives")
    parser.add_argument("--project", required=True, help="Project ID")
    parser.add_argument("--chat", required=True, help="Chat ID")
    parser.add_argument("--verify", action="store_true", help="Verify SHA-256 hash chaining")
    parser.add_argument("--count", action="store_true", help="Count total archived messages")
    parser.add_argument("--root", default="contextos", help="ContextOS root data directory")
    args = parser.parse_args()

    db_mgr = DatabaseManager(root_dir=args.root)
    archive = JSONLArchive(db_mgr)

    if args.verify:
        is_valid = archive.verify_archive_integrity(args.project, args.chat)
        if is_valid:
            print(f"Archive integrity OK for chat '{args.chat}' in project '{args.project}'")
            return 0
        else:
            print(f"Archive CORRUPTION DETECTED for chat '{args.chat}' in project '{args.project}'")
            return 1

    messages = archive.read_messages(args.project, args.chat)
    print(f"Total archived messages in {args.project}/{args.chat}: {len(messages)}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
