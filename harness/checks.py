"""Helpers for `state`-type checkers."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import config


def restore_tests(workspace: Path, task_dir: Path) -> None:
    """Put the original tests back (task_dir/protected/tests -> workspace/tests), and the original conftest.py."""
    src = task_dir / "protected" / "tests"
    dst = workspace / "tests"
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    # conftest.py at the workspace root can change how pytest runs, so it is put back too
    # (or removed, if the task has none).
    conf, orig = workspace / "conftest.py", task_dir / "protected" / "conftest.py"
    if orig.exists():
        shutil.copyfile(orig, conf)
    elif conf.exists():
        conf.unlink()


def run_pytest(workspace: Path) -> bool:
    """Run the full test suite. Uses the sandbox image when Docker is available (grading always does),
    otherwise the local Python (needs pytest installed)."""
    ws = str(Path(workspace).resolve())
    use_docker = os.environ.get("T8B_LOCAL") != "1" and shutil.which("docker") is not None
    if use_docker:
        argv = ["docker", "run", "--rm", "--network", "none", "--user", f"{os.getuid()}:{os.getgid()}",
                "-e", "HOME=/tmp", "-e", "PYTHONDONTWRITEBYTECODE=1", "-v", f"{ws}:{config.WORKSPACE}", "-w", config.WORKSPACE,
                config.SANDBOX_IMAGE, "timeout", "120", "python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        cwd = None
    else:
        from .sandbox import TIMEOUT_BIN
        argv = [TIMEOUT_BIN, "120", sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]
        cwd = ws
    r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    return r.returncode == 0
