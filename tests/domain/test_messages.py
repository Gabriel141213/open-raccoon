from open_raccoon.domain.models import FinalAction, Phase, TaskStatus
from open_raccoon.domain.services.messages import finish_message, work_message
from open_raccoon.domain.services.runs import start_run
from tests.domain.test_transitions import NOW, task_in


def test_work_message_names_the_task_token_and_notes_and_forbids_the_final_action():
    task = start_run(task_in(TaskStatus.STACK), Phase.WORK, "wt_a", NOW)
    message = work_message(task, "wt_a", ["Use the existing date library"], stuck_after_minutes=20)
    assert 'task_id "T-7"' in message and 'work_token "wt_a"' in message
    assert "- Use the existing date library" in message
    assert "Do not do the final action yet" in message
    assert "every 10 minutes" in message


def test_finish_message_carries_the_chosen_final_action():
    task = task_in(TaskStatus.READY).model_copy(update={"result_branch": "raccoon/t7"})
    message = finish_message(task, "wt_b", FinalAction.OPEN_PULL_REQUEST)
    assert "Open a pull request" in message and "raccoon/t7" in message and "report_done" in message
