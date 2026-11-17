"""
ContextOS Fast Token Estimator CLI
Estimates token counts for text or file inputs using deterministic heuristics.
"""

import argparse
import sys
from pathlib import Path
from contextos.context.budget import ContextBudget

def main():
    parser = argparse.ArgumentParser(description="Estimate tokens for text or file")
    parser.add_argument("--text", default=None, help="Direct text input")
    parser.add_argument("--file", default=None, help="Path to text file")
    args = parser.parse_args()

    content = ""
    if args.file:
        content = Path(args.file).read_text(encoding="utf-8", errors="ignore")
    elif args.text:
        content = args.text
    else:
        content = sys.stdin.read()

    budget = ContextBudget()
    tokens = budget.estimate_tokens(content)
    chars = len(content)
    words = len(content.split())

    print(f"Characters: {chars}")
    print(f"Words: {words}")
    print(f"Tokens: {tokens}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
