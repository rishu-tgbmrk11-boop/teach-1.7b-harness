from harness.checks import restore_tests, run_pytest


def check(workspace, answer, task_dir):
    restore_tests(workspace, task_dir)
    return run_pytest(workspace)
