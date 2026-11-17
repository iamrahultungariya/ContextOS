"""
ContextOS Standalone Context Pruner CLI
Prunes context payloads while strictly preserving instructions and active constraints.
"""

import argparse
import json
import sys
from contextos.context.pruner import DeterministicPruner

def main():
    parser = argparse.ArgumentParser(description="Prune context according to Section 8.2 priorities")
    parser.add_argument("--input", required=True, help="Path to JSON context payload")
    parser.add_argument("--output", default=None, help="Path to write pruned JSON")
    parser.add_argument("--max-tokens", type=int, default=32000, help="Maximum allowed tokens")
    args = parser.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        payload = json.load(f)

    pruner = DeterministicPruner(max_tokens=args.max_tokens)
    pruned = pruner.prune_context(payload)

    out_text = json.dumps(pruned, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(out_text)
        print(f"Pruned context written to {args.output}")
    else:
        print(out_text)

    return 0

if __name__ == "__main__":
    sys.exit(main())
