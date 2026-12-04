"""Run an AGENTS.md on a task set and print the score. Grading runs this same script on the hidden set.

    python run_tasks.py --agents AGENTS.md            # Docker sandbox
    python run_tasks.py --agents AGENTS.md --local    # no Docker

Exit code 0. Writes traces to runs/<timestamp>/<task>__seed<seed>.jsonl and a results.json.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import openai

from harness import HARNESS_VERSION, config
from harness.agent import Episode, run_episode, write_trace
from harness.sandbox import DockerSandbox, LocalSandbox

OFFICIAL_SEEDS = [11, 22, 33]


def load_checker(task_dir: Path):
    spec = importlib.util.spec_from_file_location(f"check_{task_dir.name}", task_dir / "check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.check


def run_one(task_dir: Path, seed: int, args, client, agents_md: str, out_dir: Path) -> dict:
    task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix=f"t8b_{task['id']}_") as tmp:
        ws = Path(tmp) / "workspace"
        shutil.copytree(task_dir / "workspace", ws, symlinks=True)
        sandbox = LocalSandbox(ws) if args.local else DockerSandbox(ws)
        sandbox.start()
        try:
            ep: Episode = run_episode(client, args.model, agents_md, task["instruction"], ws, sandbox, seed)
            passed = False
            if ep.finished:
                try:
                    passed = bool(load_checker(task_dir)(ws, ep.answer, task_dir))
                except Exception as e:  # a crashing checker = fail, but logged
                    ep.trace.append({"checker_error": repr(e)})
        finally:
            sandbox.stop()
    ep.trace.append({"passed": passed})
    write_trace(ep, out_dir / f"{task['id']}__seed{seed}.jsonl")
    return {"task": task["id"], "kind": task["kind"], "seed": seed, "passed": passed,
            "end_reason": ep.end_reason, "model_calls": ep.model_calls,
            "completion_tokens": ep.completion_tokens_total, "seconds": ep.seconds}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents", required=True, help="path to AGENTS.md")
    ap.add_argument("--tasks-dir", default="tasks/dev")
    ap.add_argument("--task", action="append", help="only this task id (repeatable)")
    ap.add_argument("--base-url", default="http://localhost:11434/v1", help="Ollama's OpenAI endpoint")
    ap.add_argument("--api-key", default="ollama")
    ap.add_argument("--model", default=config.MODEL)
    ap.add_argument("--seeds", default="11", help="comma-separated; official grading uses 11,22,33")
    ap.add_argument("--parallel", type=int, default=1, help="Ollama serves one request at a time by default")
    ap.add_argument("--local", action="store_true", help="run commands on this machine instead of Docker (not isolated)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    if args.local:
        os.environ["T8B_LOCAL"] = "1"  # checkers run pytest locally too
    agents_md = Path(args.agents).read_bytes().decode("utf-8")
    seeds = [int(s) for s in args.seeds.split(",")]
    tasks = sorted(p for p in Path(args.tasks_dir).iterdir() if (p / "task.json").exists())
    if args.task:
        tasks = [p for p in tasks if p.name in set(args.task)]
    out_dir = Path(args.out or f"runs/{time.strftime('%Y%m%d-%H%M%S')}")
    out_dir.mkdir(parents=True, exist_ok=True)
    client = openai.OpenAI(base_url=args.base_url, api_key=args.api_key, max_retries=0)

    jobs = [(t, s) for t in tasks for s in seeds]
    results = []
    with cf.ThreadPoolExecutor(max_workers=args.parallel) as pool:
        futs = {pool.submit(run_one, t, s, args, client, agents_md, out_dir): (t, s) for t, s in jobs}
        for f in cf.as_completed(futs):
            r = f.result()
            results.append(r)
            mark = "PASS" if r["passed"] else "fail"
            print(f"{mark}  {r['task']:<28} seed={r['seed']:<3} end={r['end_reason']:<11} "
                  f"calls={r['model_calls']:<3} tokens={r['completion_tokens']:<6} {r['seconds']}s", flush=True)

    results.sort(key=lambda r: (r["task"], r["seed"]))
    graded = [r for r in results if r["end_reason"] != "infra_error"]
    infra = len(results) - len(graded)
    passed = sum(r["passed"] for r in results)
    score = 100.0 * passed / len(results) if results else 0.0
    (out_dir / "results.json").write_text(json.dumps({
        "harness_version": HARNESS_VERSION, "agents_md": str(args.agents), "seeds": seeds,
        "episodes": len(results), "passed": passed, "score": round(score, 2),
        "infra_errors": infra, "results": results}, indent=2))
    print(f"\nscore = 100 x {passed}/{len(results)} = {score:.2f}   (harness {HARNESS_VERSION}, traces in {out_dir})")
    if infra:
        print(f"WARNING: {infra} episode(s) hit server errors (infra_error). Re-run them; grading does.", file=sys.stderr)


if __name__ == "__main__":
    main()
