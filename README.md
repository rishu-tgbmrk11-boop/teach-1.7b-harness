# Teach the 1.7B: prompt engineering for a Qwen3-1.7B agent

Hackathon entry for **Harness Engineering: Teach the 1.7B**. The goal is to write the single system
prompt (`AGENTS.md`) that makes a small model, Qwen3-1.7B (served by Ollama as `teach-1.7b`),
solve agentic tasks with a fixed tool harness: fix failing tests, look up facts in files, compute
values from data, and stay robust to tricky inputs.

The harness, model settings, Dockerfile, dev tasks and checkers are the **official kit, kept as shipped**.
My work is in `candidates/`, `runs/` and `submission/`.

## Submission

| File | What it is |
|---|---|
| [`submission/AGENTS.md`](submission/AGENTS.md) | The submitted prompt: `candidates/v5-final.md`, 1,016 Qwen tokens (limit 3,000) |
| [`submission/learned.txt`](submission/learned.txt) | What I learned, at most 150 words |
| [`submission/chats/`](submission/chats/) | Full, unedited AI session exports used for the work |

The root `AGENTS.md` is the kit's original baseline prompt, kept unchanged for comparison.

## Results (seed 11, official model, Docker sandbox)

Full dev set = 8 tasks: two bug fixes (a), two lookups (b), two data calculations (c), two robustness tasks (d).

| Prompt | Tasks run | Passed | Notes |
|---|---|---|---|
| baseline `AGENTS.md` | 1 (smoke) | 1/1 | One-line shipped prompt |
| `v1` | 8 | 2/8 | Compact rule-based prompt |
| `v2` | 5 | 1/5 | Added "verify before finishing" rules; the model made zero run calls |
| `v3` | 5 | 1/5 | Ineligible: contained practice-specific examples |
| `v4` | 2 | 0/2 | |
| **`v5-clean`** | 8 | **3/8** | Best measured; submitted as `v5-final` (two example numbers swapped for invented ones) |
| `v6` | 8 | 2/8 | Required native tool-call syntax: ended call-limit loops, but more wrong answers |
| `v7` | 3 | 0/3 | Data-only screen |
| `v8`–`v11` | 4 | 0–1/4 | Screens on the same four failing tasks |
| `v12` | 7 | 2/7 | Run stopped by low memory before the 8th task; first pass ever on a02 |

Per-task results are in each `runs/*/results.json`, and a summary is in [`run-evidence.txt`](run-evidence.txt).
Single-seed results at temperature 0.6 are noisy: a one-task difference is within run-to-run variation.

## What I learned about the 1.7B model

- **It follows concrete examples, not abstract rules.** Section-style rules ("run the tests first") were
  usually ignored, and its plans came from habit (list the folder, search, read the file). Exact example tool
  calls were copied, the good ones (a pytest command) and the bad ones (it once answered with an example
  number from the prompt). Examples must therefore use invented values and placeholder answers.
- **Typed-out tool calls cause loops.** It often wrote `finish {...}` as plain text; the harness ignores
  that, and the model repeated it until the 25-call limit. Showing the native `<tool_call>` format stopped this.
- **Reading data files breaks it.** When it opens a CSV or JSON file to compute by hand, its thinking hits the
  2,048-token cap and the turn is wasted. Computing with a Python `run` call works when it chooses to do so.
- **Fixing one failure exposes the next.** Only full-set measurements, ideally on several seeds, should decide
  which prompt to keep.
- `/no_think` in the system prompt does not turn thinking off on this Ollama endpoint.

## Layout

```
harness/            official harness (agent loop, tools, sandbox, checks), unchanged
tasks/dev/          8 official practice tasks with checkers
candidates/         every prompt version tried (v1 to v12, v5-clean, v5-final)
runs/               benchmark outputs: results.json + one trace per task
submission/         exactly what was submitted
run_tasks.py        official runner;  show_trace.py: trace viewer;  count_tokens.py: token counter
competition-brief.pdf   the official problem statement
```

## Reproduce

Requires Ubuntu/WSL, [uv](https://docs.astral.sh/uv/), Docker and Ollama with the kit's model
(`ollama create teach-1.7b -f Modelfile`).

```bash
docker build -t harness-sandbox:1 .
uv run --python 3.12 --with-requirements requirements.txt python count_tokens.py submission/AGENTS.md
uv run --python 3.12 --with-requirements requirements.txt python run_tasks.py --agents submission/AGENTS.md --seeds 11 --out runs/check-11
uv run --python 3.12 --with-requirements requirements.txt python show_trace.py runs/check-11/b01_ledger_port__seed11.jsonl
```

Ollama with a 16k context used about 7 GB of RAM inside WSL here; close other apps during full runs.
