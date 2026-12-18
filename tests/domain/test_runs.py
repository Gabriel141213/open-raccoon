from datetime import timedelta

import pytest

from open_raccoon.domain.exceptions import RunNotActive, WrongPhase, WrongWorkToken
from open_raccoon.domain.models import Phase, TaskStatus
from open_raccoon.domain.services.runs import (
    is_silent,
    mark_stuck,
    record_report,
    require_current_run,
    start_run,
)
from tests.domain.test_transitions import NOW, task_in


def test_a_new_run_replaces_the_token_and_keeps_the_session():
    first = start_run(task_in(TaskStatus.STACK), Phase.WORK, "wt_a", NOW)
    ready = first.model_copy(update={"status": TaskStatus.READY})
    second = start_run(ready, Phase.FINISH, "wt_b", NOW)
    assert (first.run.number, second.run.number) == (1, 2)
    assert second.status == TaskStatus.FINISHING
    assert first.session_key == second.session_key == "raccoon:T-7"
    with pytest.raises(WrongWorkToken):
        require_current_run(second, "wt_a", frozenset({Phase.FINISH}))


def test_a_report_for_the_wrong_phase_is_refused():
    working = start_run(task_in(TaskStatus.STACK), Phase.WORK, "wt_a", NOW)
    with pytest.raises(WrongPhase):
        require_current_run(working, "wt_a", frozenset({Phase.FINISH}))


def test_a_cancelled_task_refuses_even_its_current_token():
    working = start_run(task_in(TaskStatus.STACK), Phase.WORK, "wt_a", NOW)
    cancelled = working.model_copy(update={"status": TaskStatus.CANCELLED})
    with pytest.raises(RunNotActive, match="cancelled"):
        require_current_run(cancelled, "wt_a", frozenset({Phase.WORK}))


def test_a_run_is_silent_only_after_the_limit_since_the_last_report():
    working = start_run(task_in(TaskStatus.STACK), Phase.WORK, "wt_a", NOW)
    limit = timedelta(minutes=20)
    assert not is_silent(working, NOW + timedelta(minutes=19), limit)
    reported = record_report(working, NOW + timedelta(minutes=15))
    assert not is_silent(reported, NOW + timedelta(minutes=30), limit)
    assert is_silent(reported, NOW + timedelta(minutes=35), limit)


def test_stuck_remembers_which_run_to_retry():
    finishing = start_run(task_in(TaskStatus.READY), Phase.FINISH, "wt_a", NOW)
    stuck = mark_stuck(finishing, "silent", NOW)
    assert (stuck.status, stuck.stuck_from, stuck.stuck_reason) == (TaskStatus.STUCK, Phase.FINISH, "silent")
