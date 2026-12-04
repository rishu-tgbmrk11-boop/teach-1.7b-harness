"""Print what the model did in one episode, readably.

    python show_trace.py                          # list the episodes of the latest run
    python show_trace.py b01_ledger_port          # show that task's episode from the latest run
    python show_trace.py runs/<time>/<file>.jsonl # show one trace file
"""

import glob
import json
import os
import sys

runs = sorted(glob.glob("runs/*/"))
arg = sys.argv[1] if len(sys.argv) > 1 else None

if arg and os.path.isfile(arg):
    path = arg
else:
    if not runs:
        sys.exit("No runs yet: run run_tasks.py first.")
    files = sorted(glob.glob(runs[-1] + "*.jsonl"))
    if not arg:
        print("Latest run:", runs[-1])
        for f in files:
            passed = json.loads(open(f, encoding="utf-8").read().splitlines()[-1]).get("passed")
            print(f"  {'PASS' if passed else 'fail'}  {os.path.basename(f)[:-6]}")
        sys.exit("\nShow one with: python show_trace.py <task id>")
    match = [f for f in files if os.path.basename(f).startswith(arg)]
    if not match:
        sys.exit(f"No episode starting with {arg!r} in {runs[-1]}")
    path = match[0]

print("episode:", path, "\n")
for line in open(path, encoding="utf-8"):
    r = json.loads(line)
    if "call" not in r:
        print(r)
        continue
    print(f"--- model call {r['call']}  (prompt {r['prompt_tokens']} tok, output {r['completion_tokens']} tok, {r['finish_reason']})")
    if r.get("reasoning"):
        t = r["reasoning"]
        print("[thinking]", t[:800] + (" ..." if len(t) > 800 else ""))
    if r.get("content"):
        print("[text]", r["content"][:800])
    for tc in r["tool_calls"]:
        print(f"[tool] {tc['name']}({tc['arguments'][:300]})")
        print("   ->", tc["result"][:600].replace("\n", "\n      "))
    if r.get("nudged"):
        print("[harness] no tool call, so the harness added the 'You did not call a tool' message")
