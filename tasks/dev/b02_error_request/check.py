from harness.answers import text_matches


def check(workspace, answer, task_dir):
    return text_matches(answer, 'req-8a9fd7d5')
