"""Prints the reward of every Harbor trial under a jobs folder: python scripts/rewards.py jobs"""

import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else "jobs")
rows = []
for reward in sorted(root.rglob("verifier/reward.txt")):
    rel = reward.relative_to(root).parts
    rows.append((rel[0], rel[1], reward.read_text().strip()))
width = max((len(r[0]) for r in rows), default=4)
print(f"{'task'.ljust(width)}  agent   reward")
for task, agent, value in rows:
    print(f"{task.ljust(width)}  {agent.ljust(6)}  {value}")
expected = {"nop": "0.0", "oracle": "1.0"}
bad = [r for r in rows if r[1] in expected and float(r[2]) != float(expected[r[1]])]
print("ALL PASS" if rows and not bad else f"MISMATCH: {bad}")
sys.exit(1 if bad or not rows else 0)
