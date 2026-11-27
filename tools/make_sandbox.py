#!/usr/bin/env python3
"""Build contract_sandbox.py from contract.py.

The sandbox build is the same contract with six time constants shortened so a
whole deal lifecycle fits into a short GenLayer Studio session:

  MODE                          "production" -> "sandbox"
  DAY_SECONDS                   86400        -> 180   (one brief "day" lasts 3 minutes)
  APPEAL_WINDOW_SECONDS         172800       -> 180
  RETRY_SECONDS                 3600         -> 0
  INCONCLUSIVE_TIMEOUT_SECONDS  604800       -> 600
  SUBMITTED_TIMEOUT_SECONDS     604800       -> 600

Nothing else changes. --check exits 1 when the committed sandbox file is stale.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "contract.py")
TARGET = os.path.join(ROOT, "contract_sandbox.py")

CHANGES = (
    ('    MODE = "production"', '    MODE = "sandbox"'),
    ("    DAY_SECONDS = 86400", "    DAY_SECONDS = 180"),
    ("    APPEAL_WINDOW_SECONDS = 172800", "    APPEAL_WINDOW_SECONDS = 180"),
    ("    RETRY_SECONDS = 3600", "    RETRY_SECONDS = 0"),
    ("    INCONCLUSIVE_TIMEOUT_SECONDS = 604800", "    INCONCLUSIVE_TIMEOUT_SECONDS = 600"),
    ("    SUBMITTED_TIMEOUT_SECONDS = 604800", "    SUBMITTED_TIMEOUT_SECONDS = 600"),
)


def build(source):
    lines = source.split("\n")
    for old, new in CHANGES:
        hits = [i for i, line in enumerate(lines) if line == old]
        if len(hits) != 1:
            raise SystemExit(f"expected exactly one line {old!r} in contract.py, found {len(hits)}")
        lines[hits[0]] = new
    return "\n".join(lines)


def main(argv):
    with open(SOURCE, encoding="utf-8") as handle:
        result = build(handle.read())
    if "--check" in argv:
        try:
            with open(TARGET, encoding="utf-8") as handle:
                current = handle.read()
        except FileNotFoundError:
            current = None
        if current != result:
            print("contract_sandbox.py is stale: run python3 tools/make_sandbox.py")
            return 1
        print("contract_sandbox.py is up to date")
        return 0
    with open(TARGET, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(result)
    print(f"wrote {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
