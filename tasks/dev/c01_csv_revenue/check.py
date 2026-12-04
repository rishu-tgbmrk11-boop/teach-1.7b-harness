from harness.answers import number_matches

EXPECTED = 116349.41


def check(workspace, answer, task_dir):
    return number_matches(answer, EXPECTED)
