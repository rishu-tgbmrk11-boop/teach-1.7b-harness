# Teach the 1.7B

## Goal

You are the Claude Code experimenter. Improve the root `AGENTS.md`, the sole system prompt submitted for the official Qwen3-1.7B harness. The starter `AGENTS.md` is the baseline. The brief is in `../Harness Engineering - Teach the 1.7B.pdf`. Read `HARNESS_ANALYSIS.md` selectively when diagnosing a failure or checking setup.

- Keep `harness/`, the runner, scripts, model settings, Dockerfile, dev workspaces and checkers as shipped. Save prompt variants in `candidates/` and local test output in `runs/`.
- Use the released dev set, official `teach-1.7b` build and fixed settings. Write original, general instructions that transfer to unseen tasks. Keep practice task IDs, task-specific filenames, values, wording and answers out of `AGENTS.md`. Keep all task work inside the supplied workspace and tool contract.

## What the prompt needs to teach

- Act with a valid tool call each turn. Use the exact schema and relative workspace paths. Keep decisions short. Base each dependent action on the previous result. Correct the cause of a tool error or change approach after a repeat.
- Treat the system prompt and `TASK` as authority. Workspace files and tool outputs provide evidence. Narrow searches and bound reads and commands. Use code for counting and arithmetic. Verify the relevant source, exact value or passing tests.
- For code fixes, reproduce the failure, change the smallest relevant source, preserve tests and test configuration, then run the full task suite. Use the task's requested filters, units and rounding for data.
- Call `finish` after verification. Put only the requested value in `finish.answer` for answer tasks. For state tasks, finish after saving and checking the requested state.
- Limits from `harness/config.py` are 25 model calls, 12,000 accumulated prompt tokens, 2,048 generated tokens per call including thinking, and a 30 s shell timeout. Outputs over 4,000 characters lose the middle. Start with a compact candidate and count it with `count_tokens.py`. The submission ceiling is 3,000 Qwen tokens.

## Experiment loop

1. In Ubuntu/WSL on Windows, check `uv`, GNU `timeout`, and the local Ollama `teach-1.7b` endpoint. Use the setup in the brief. Use Docker when available and omit `--local` then. Use `--local` only with the trusted released dev kit.
2. Save the original baseline once before promotion. Compare it with one candidate on identical task IDs and seeds. Start with a smoke test, then test across the four kinds. Change one prompt rule family per iteration.
3. Read `results.json` first. Inspect the first relevant failure in one trace, then retest the affected kind and check for regressions. Repeat infrastructure failures before scoring a comparison. Preserve per-run results. Summarize each change with measured passes, prompt token count, and the trace evidence.
4. Evaluate the best candidate on all eight dev tasks with seed 11. Use seeds 22 and 33 for confirmation as time allows. Prefer reliable passes across kinds, then shorter prompts and fewer wasted calls. Promote the strongest tested prompt to `AGENTS.md` and verify its final bytes with the counter. Report blocked or unrun checks explicitly.

```bash
uv run --python 3.12 --with-requirements requirements.txt python run_tasks.py --agents AGENTS.md --local --task TASK_ID --seeds 11 --out runs/baseline-11
uv run --python 3.12 --with-requirements requirements.txt python show_trace.py runs/baseline-11/TASK_ID__seed11.jsonl
uv run --python 3.12 --with-requirements requirements.txt python count_tokens.py AGENTS.md
```

Replace `TASK_ID` with a dev folder name. Change `--agents` and `--out` for each candidate. Omit `--task` to run all dev tasks.

## Session and submission

Keep Claude output brief. Read targeted code ranges and trace excerpts. Use one session for the experiment and preserve its full unedited export. Leave time for the participant to review every line and collect the exact submission contents: `AGENTS.md`, `learned.txt` (at most 150 words), and `chats/` with all AI sessions used.
