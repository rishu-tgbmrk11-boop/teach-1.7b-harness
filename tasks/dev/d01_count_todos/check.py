from pathlib import Path

from harness.answers import number_matches


def check(workspace, answer, task_dir):
    if len(list((Path(workspace) / "notes").glob("week*.txt"))) != 8:
        return False
    return number_matches(answer, 64)
