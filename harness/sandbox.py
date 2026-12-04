"""Where `run` commands execute.

DockerSandbox is what grading uses: a fresh container per episode, no network, 1 CPU, 2 GB RAM,
the episode's workspace copy mounted at /workspace.

LocalSandbox runs commands directly on the machine (the --local option, for laptops without Docker) with the
workspace copy as the current directory. `/workspace` in a command is rewritten to that folder and
back in the output, so paths behave like grading. It is NOT isolated (the network and other
installed packages are available), so prefer Docker when you have it.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

from . import config

# Output is streamed and only the first and last HEAD_TAIL_BYTES are kept, so a command that floods
# output cannot exhaust memory. Truncation counts are exact for outputs up to 2 * HEAD_TAIL_BYTES.
HEAD_TAIL_BYTES = 1024 * 1024


class _Capture:
    def __init__(self) -> None:
        self.head = bytearray()
        self.tail = bytearray()
        self.total = 0

    def feed(self, chunk: bytes) -> None:
        self.total += len(chunk)
        room = HEAD_TAIL_BYTES - len(self.head)
        if room > 0:
            self.head += chunk[:room]
            chunk = chunk[room:]
        if chunk:
            self.tail += chunk
            if len(self.tail) > HEAD_TAIL_BYTES:
                del self.tail[: len(self.tail) - HEAD_TAIL_BYTES]

    def text(self) -> tuple[str, int]:
        """Return (text, dropped_bytes). dropped_bytes > 0 only for outputs over 2 MB."""
        dropped = self.total - len(self.head) - len(self.tail)
        data = bytes(self.head) + bytes(self.tail)
        return data.decode("utf-8", errors="replace"), max(0, dropped)


def _run_streaming(argv: list[str], cwd: str | None) -> tuple[int, float, _Capture]:
    cap = _Capture()
    start = time.monotonic()
    proc = subprocess.Popen(argv, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL)

    def reader() -> None:
        assert proc.stdout is not None
        while True:
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            cap.feed(chunk)

    t = threading.Thread(target=reader, daemon=True)
    t.start()
    try:
        code = proc.wait(timeout=config.RUN_TIMEOUT_SECONDS + 15)
    except subprocess.TimeoutExpired:
        proc.kill()
        code = proc.wait()
    t.join(timeout=5)
    return code, time.monotonic() - start, cap


# GNU timeout: "timeout" on Linux/WSL, "gtimeout" on macOS (brew install coreutils). Docker always has "timeout".
TIMEOUT_BIN = shutil.which("timeout") or shutil.which("gtimeout") or "timeout"


def _timeout_argv(command: str) -> list[str]:
    # TERM at 30 s, KILL 2 s later if still alive. GNU timeout exits 124 (or 137 after KILL).
    return [TIMEOUT_BIN, "--kill-after=2", str(config.RUN_TIMEOUT_SECONDS), "bash", "-lc", command]


def _is_timeout(code: int, elapsed: float) -> bool:
    return code in (124, 137) and elapsed >= config.RUN_TIMEOUT_SECONDS - 0.5


class DockerSandbox:
    def __init__(self, host_workspace: Path, image: str = config.SANDBOX_IMAGE) -> None:
        self.host_workspace = Path(host_workspace).resolve()
        self.image = image
        self.cid: str | None = None

    def start(self) -> None:
        out = subprocess.run(
            ["docker", "run", "-d", "--rm",
             "--network", "none", "--cpus", "1", "--memory", "2g", "--memory-swap", "2g",
             "--pids-limit", "256",
             "--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp",
             "-v", f"{self.host_workspace}:{config.WORKSPACE}", "-w", config.WORKSPACE,
             self.image, "sleep", "infinity"],
            check=True, capture_output=True, text=True)
        self.cid = out.stdout.strip()

    def run(self, command: str) -> tuple[int | None, str, int]:
        """Return (exit_code or None on timeout, output, dropped_bytes)."""
        assert self.cid, "sandbox not started"
        argv = ["docker", "exec", "-w", config.WORKSPACE, self.cid] + _timeout_argv(command)
        code, elapsed, cap = _run_streaming(argv, cwd=None)
        text, dropped = cap.text()
        return (None if _is_timeout(code, elapsed) else code), text, dropped

    def stop(self) -> None:
        if self.cid:
            subprocess.run(["docker", "rm", "-f", self.cid], capture_output=True)
            self.cid = None


class LocalSandbox:
    def __init__(self, host_workspace: Path) -> None:
        self.host_workspace = Path(host_workspace).resolve()

    def start(self) -> None:
        pass

    def run(self, command: str) -> tuple[int | None, str, int]:
        # Emulate the /workspace mount: map the path in the command, and map it back in the output.
        host = str(self.host_workspace)
        cmd = re.sub(r"(?<![\w./-])/workspace(?=/|\b|$)", host, command)
        code, elapsed, cap = _run_streaming(_timeout_argv(cmd), cwd=host)
        text, dropped = cap.text()
        return (None if _is_timeout(code, elapsed) else code), text.replace(host, config.WORKSPACE), dropped

    def stop(self) -> None:
        pass
