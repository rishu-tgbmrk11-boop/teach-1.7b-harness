"""The 7 tools. TOOL_SCHEMAS is exactly what the model is shown (via the Qwen3 chat template)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import config

TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "list_dir",
        "description": "List the entries of one directory (not recursive), sorted by name. Directories end with '/'.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "Directory, relative to /workspace or absolute inside /workspace. Default '.'."},
        }, "required": []}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read lines of a text file. Output starts with '[lines A-B of TOTAL]', then one '<line number>| <text>' per line.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File, relative to /workspace or absolute inside /workspace."},
            "offset": {"type": "integer", "description": "First line to return, counting from 1. Default 1."},
            "limit": {"type": "integer", "description": "Number of lines to return. Default 200, maximum 400."},
        }, "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "search",
        "description": "Search text files under a path (recursively) for a Python regular expression, line by line. Returns 'file:line: text' per match, at most 50.",
        "parameters": {"type": "object", "properties": {
            "pattern": {"type": "string", "description": "Python 're' regular expression."},
            "path": {"type": "string", "description": "File or directory to search. Default '.'."},
        }, "required": ["pattern"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Replace old_text with new_text in a file. old_text must occur exactly once in the file.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File to edit."},
            "old_text": {"type": "string", "description": "Exact text to replace; must occur exactly once."},
            "new_text": {"type": "string", "description": "Replacement text."},
        }, "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Create or overwrite a file with the given content. Missing parent directories are created.",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "File to write."},
            "content": {"type": "string", "description": "Full new content of the file."},
        }, "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "run",
        "description": "Run a bash command in /workspace (no network, 30 second timeout). Returns 'exit_code: <n>' then stdout and stderr merged.",
        "parameters": {"type": "object", "properties": {
            "command": {"type": "string", "description": "Command, run as: bash -lc \"<command>\"."},
        }, "required": ["command"]}}},
    {"type": "function", "function": {
        "name": "finish",
        "description": "End the task. Give the final answer if the task asks for one; otherwise a short summary.",
        "parameters": {"type": "object", "properties": {
            "answer": {"type": "string", "description": "Final answer, in exactly the format the task asks for."},
        }, "required": ["answer"]}}},
]

_SPECS = {s["function"]["name"]: s["function"]["parameters"] for s in TOOL_SCHEMAS}


class ToolError(Exception):
    pass


def truncate(text: str, extra_dropped: int = 0) -> str:
    """Apply the 4,000-character rule. extra_dropped = bytes already dropped by streaming capture."""
    limit = config.RESULT_MAX_CHARS
    if len(text) <= limit:
        return text
    half = limit // 2
    removed = len(text) - limit + extra_dropped
    return text[:half] + f"\n...[truncated {removed} characters]...\n" + text[-half:]


def validate(name: str, raw_args: str | None) -> dict:
    if name not in _SPECS:
        raise ToolError(f"unknown tool '{name}'. Available tools: {', '.join(_SPECS)}")
    try:
        args = json.loads(raw_args) if raw_args not in (None, "") else {}
    except json.JSONDecodeError as e:
        raise ToolError(f"arguments are not valid JSON ({e.msg} at position {e.pos})")
    if not isinstance(args, dict):
        raise ToolError("arguments must be a JSON object")
    spec = _SPECS[name]
    props = spec["properties"]
    for k in args:
        if k not in props:
            raise ToolError(f"unexpected argument '{k}' for {name}. Allowed: {', '.join(props) or 'none'}")
    for k in spec["required"]:
        if k not in args:
            raise ToolError(f"missing required argument '{k}' for {name}")
    for k, v in args.items():
        want = props[k]["type"]
        if want == "string" and not isinstance(v, str):
            raise ToolError(f"argument '{k}' must be a string")
        if want == "integer" and (not isinstance(v, int) or isinstance(v, bool)):
            raise ToolError(f"argument '{k}' must be an integer")
    return args


class Tools:
    def __init__(self, host_workspace: Path, sandbox) -> None:
        self.root = Path(host_workspace).resolve()
        self.sandbox = sandbox

    # ---- paths -------------------------------------------------------------------------------
    def _resolve(self, p: str) -> Path:
        ws = config.WORKSPACE
        if p == ws or p.startswith(ws + "/"):
            rel = p[len(ws):].lstrip("/")
        elif p.startswith("/"):
            raise ToolError(f"path '{p}' is outside /workspace")
        else:
            rel = p
        host = (self.root / rel).resolve()
        if host != self.root and self.root not in host.parents:
            raise ToolError(f"path '{p}' is outside /workspace")
        return host

    def _show(self, host: Path) -> str:
        rel = host.relative_to(self.root).as_posix()
        return "." if rel == "." else rel

    # ---- dispatch ----------------------------------------------------------------------------
    def call(self, name: str, raw_args: str | None) -> tuple[str, bool, str | None]:
        """Run one tool call. Returns (result_text, finished, answer)."""
        try:
            args = validate(name, raw_args)
            if name == "finish":
                return "Task finished.", True, args["answer"]
            if name == "run":
                return self._run(**args), False, None  # _run applies the 4,000-character rule itself
            result = getattr(self, "_" + name)(**args)
        except ToolError as e:
            result = f"ERROR: {e}"
        return truncate(result), False, None

    # ---- tools -------------------------------------------------------------------------------
    def _list_dir(self, path: str = ".") -> str:
        d = self._resolve(path)
        if not d.exists():
            raise ToolError(f"no such directory: {path}")
        if not d.is_dir():
            raise ToolError(f"not a directory: {path}")
        names = sorted(os.listdir(d))
        lines = [n + "/" if (d / n).is_dir() else n for n in names]
        if not lines:
            return "(empty directory)"
        cap = config.LIST_DIR_MAX_ENTRIES
        if len(lines) > cap:
            lines = lines[:cap] + [f"... ({len(names) - cap} more)"]
        return "\n".join(lines)

    def _read_file(self, path: str, offset: int = 1, limit: int = config.READ_FILE_DEFAULT_LIMIT) -> str:
        f = self._resolve(path)
        if not f.exists():
            raise ToolError(f"no such file: {path}")
        if f.is_dir():
            raise ToolError(f"is a directory, not a file: {path}")
        if offset < 1:
            raise ToolError("offset must be 1 or more")
        if limit < 1:
            raise ToolError("limit must be 1 or more")
        limit = min(limit, config.READ_FILE_MAX_LIMIT)
        lines = f.read_bytes().decode("utf-8", errors="replace").splitlines()
        total = len(lines)
        if total == 0:
            return "[lines 0-0 of 0]"
        if offset > total:
            raise ToolError(f"offset {offset} is past the end of the file ({total} lines)")
        end = min(total, offset + limit - 1)
        body = "\n".join(f"{i}| {lines[i - 1]}" for i in range(offset, end + 1))
        return f"[lines {offset}-{end} of {total}]\n{body}"

    def _search(self, pattern: str, path: str = ".") -> str:
        try:
            rx = re.compile(pattern)
        except re.error as e:
            raise ToolError(f"invalid regular expression: {e}")
        base = self._resolve(path)
        if not base.exists():
            raise ToolError(f"no such file or directory: {path}")
        files: list[Path] = []
        if base.is_file():
            files = [base]
        else:
            for dirpath, dirnames, filenames in os.walk(base):
                dirnames.sort()
                for fn in sorted(filenames):
                    files.append(Path(dirpath) / fn)
        matches: list[str] = []
        total = 0
        for fp in files:
            try:
                if fp.is_symlink() or fp.stat().st_size > config.SEARCH_MAX_FILE_BYTES:
                    continue
                data = fp.read_bytes()
            except OSError:
                continue
            if b"\x00" in data[: config.SEARCH_BINARY_SNIFF_BYTES]:
                continue
            for i, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
                if rx.search(line):
                    total += 1
                    if len(matches) < config.SEARCH_MAX_MATCHES:
                        matches.append(f"{self._show(fp)}:{i}: {line}")
        if total == 0:
            return "No matches."
        out = "\n".join(matches)
        if total > len(matches):
            out += f"\n... ({total - len(matches)} more matches)"
        return out

    def _edit_file(self, path: str, old_text: str, new_text: str) -> str:
        f = self._resolve(path)
        if not f.is_file():
            raise ToolError(f"no such file: {path}")
        if old_text == "":
            raise ToolError("old_text must not be empty")
        with open(f, encoding="utf-8", errors="replace", newline="") as fh:
            text = fh.read()
        n = text.count(old_text)
        if n != 1:
            raise ToolError(f"old_text found {n} times in {path} (must be exactly 1)")
        with open(f, "w", encoding="utf-8", newline="") as fh:
            fh.write(text.replace(old_text, new_text, 1))
        return f"Edited {self._show(f)}."

    def _write_file(self, path: str, content: str) -> str:
        f = self._resolve(path)
        if f.is_dir():
            raise ToolError(f"is a directory, not a file: {path}")
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "w", encoding="utf-8", newline="") as fh:
            fh.write(content)
        return f"Wrote {len(content)} characters to {self._show(f)}."

    def _run(self, command: str) -> str:
        code, output, dropped = self.sandbox.run(command)
        head = "exit_code: timeout" if code is None else f"exit_code: {code}"
        return truncate(f"{head}\n{output}", extra_dropped=dropped)
