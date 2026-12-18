import pytest

from open_raccoon.application.use_cases.propose_task import Proposal
from open_raccoon.domain.exceptions import InvalidMove, WrongPhase, WrongWorkToken
from open_raccoon.domain.models import Actor, EventKind, FinalAction, TaskStatus
from tests.conftest import World, build_world

pytestmark = pytest.mark.postgres

ISSUE = Proposal(
    title="Login button does nothing on mobile",
    description="Tapping does nothing",
    source="GitHub issues",
    source_ref="https://github.com/o/r/issues/88",
    repository="o/r",
)


async def status_of(world: World, display_id: str) -> TaskStatus:
    task, _ = await world.queries.task_with_events(display_id)
    return task.status


async def test_a_proposal_from_a_new_source_waits_in_the_backlog(world: World):
    task, created = await world.propose.execute(ISSUE, Actor.OPENCLAW)
    assert created and task.status == TaskStatus.BACKLOG and task.display_id == "T-1"
    await world.dispatcher.tick()
    assert world.openclaw.requests == []


async def test_the_same_source_item_is_not_proposed_twice(world: World):
    first, _ = await world.propose.execute(ISSUE, Actor.OPENCLAW)
    again, created = await world.propose.execute(ISSUE, Actor.OPENCLAW)
    assert not created and again.id == first.id


async def test_full_flow_with_both_approvals(world: World):
    task, _ = await world.propose.execute(ISSUE, Actor.OPENCLAW)
    await world.board.approve(task.display_id)
    await world.dispatcher.tick()
    assert await status_of(world, "T-1") == TaskStatus.WORKING
    assert world.openclaw.last.session_key == "raccoon:T-1"
    token = world.openclaw.token_for("raccoon:T-1")

    await world.agent.report_progress("T-1", token, "Reading the code", key=None)
    await world.agent.submit_result(
        "T-1", token, "Fixed the tap handler", "raccoon/t1", ["https://x/ci"], key=None
    )
    assert await status_of(world, "T-1") == TaskStatus.READY

    await world.board.approve_finish("T-1")
    assert await status_of(world, "T-1") == TaskStatus.FINISHING
    assert "Open a pull request" in world.openclaw.last.message
    finish_token = world.openclaw.token_for("raccoon:T-1")
    assert finish_token != token

    await world.agent.report_done("T-1", finish_token, "https://github.com/o/r/pull/9", "", key=None)
    done, events = await world.queries.task_with_events("T-1")
    assert done.status == TaskStatus.DONE and done.final_link == "https://github.com/o/r/pull/9"
    assert [e.kind for e in events][-1] == EventKind.DONE


async def test_sources_without_approvals_run_straight_through(world: World):
    await world.propose.execute(ISSUE, Actor.OPENCLAW)
    await world.sources.update(
        "GitHub issues", approve_start=False, approve_finish=False, final_action=FinalAction.WRITE_REPORT
    )
    second = ISSUE.model_copy(update={"source_ref": "https://github.com/o/r/issues/89"})
    task, _ = await world.propose.execute(second, Actor.OPENCLAW)
    assert task.status == TaskStatus.STACK

    await world.dispatcher.tick()
    token = world.openclaw.token_for(task.session_key)
    reply = await world.agent.submit_result(task.display_id, token, "Done", None, [], key=None)
    assert reply["status"] == "finishing"
    assert "Write a short report" in world.openclaw.last.message


async def test_updates_with_another_tasks_token_are_refused_and_logged(world: World):
    manual = Proposal(title="A")
    a, _ = await world.propose.execute(manual, Actor.YOU)
    b, _ = await world.propose.execute(manual.model_copy(update={"title": "B"}), Actor.YOU)
    two = build_world(world.queries._tasks._engine, max_parallel=2)
    await two.dispatcher.tick()
    token_a = two.openclaw.token_for(a.session_key)

    with pytest.raises(WrongWorkToken):
        await two.agent.submit_result(b.display_id, token_a, "wrong task", None, [], key=None)
    task_b, events = await two.queries.task_with_events(b.display_id)
    assert task_b.status == TaskStatus.WORKING
    assert events[-1].kind == EventKind.REFUSED_UPDATE


async def test_a_late_update_from_an_old_run_is_refused(world: World):
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    old = world.openclaw.token_for(task.session_key)
    await world.agent.submit_result(task.display_id, old, "first try", None, [], key=None)
    await world.board.send_back(task.display_id, "Add a test")
    await world.dispatcher.tick()
    assert "- Add a test" in world.openclaw.last.message

    with pytest.raises(WrongWorkToken):
        await world.agent.report_progress(task.display_id, old, "late", key=None)


async def test_done_is_refused_during_the_work_run(world: World):
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    token = world.openclaw.token_for(task.session_key)
    with pytest.raises(WrongPhase):
        await world.agent.report_done(task.display_id, token, "https://x", "", key=None)


async def test_a_repeated_report_with_the_same_key_is_applied_once(world: World):
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    token = world.openclaw.token_for(task.session_key)
    first = await world.agent.submit_result(task.display_id, token, "Done", None, [], key="k-1")
    second = await world.agent.submit_result(task.display_id, token, "Done", None, [], key="k-1")
    _, events = await world.queries.task_with_events(task.display_id)
    assert first == second
    assert [e.kind for e in events].count(EventKind.RESULT) == 1


async def test_only_free_slots_start_work(world: World):
    for title in ["A", "B"]:
        await world.propose.execute(Proposal(title=title), Actor.YOU)
    await world.dispatcher.tick()
    assert [r.session_key for r in world.openclaw.requests] == ["raccoon:T-1"]
    assert await status_of(world, "T-2") == TaskStatus.STACK


async def test_the_user_reorders_the_stack(world: World):
    for title in ["A", "B", "C"]:
        await world.propose.execute(Proposal(title=title), Actor.YOU)
    await world.board.reorder("T-3", before_id="T-1", after_id=None)
    await world.dispatcher.tick()
    assert world.openclaw.last.session_key == "raccoon:T-3"


async def test_a_silent_run_becomes_stuck_and_is_never_retried(world: World):
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    world.clock.advance(21)
    await world.dispatcher.tick()
    stuck, _ = await world.queries.task_with_events(task.display_id)
    assert stuck.status == TaskStatus.STUCK and "20 minutes" in (stuck.stuck_reason or "")
    world.clock.advance(60)
    await world.dispatcher.tick()
    assert len(world.openclaw.requests) == 1

    await world.board.retry(task.display_id)
    await world.dispatcher.tick()
    assert await status_of(world, task.display_id) == TaskStatus.WORKING
    assert len(world.openclaw.requests) == 2


async def test_a_refused_webhook_marks_the_task_stuck(world: World):
    world.openclaw.refuse_with = "HTTP 400: session key not allowed"
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    stuck, _ = await world.queries.task_with_events(task.display_id)
    assert stuck.status == TaskStatus.STUCK and "session key not allowed" in (stuck.stuck_reason or "")


async def test_a_stuck_finish_retries_the_finish_run(world: World):
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    token = world.openclaw.token_for(task.session_key)
    await world.agent.submit_result(task.display_id, token, "Done", "b", [], key=None)
    await world.board.approve_finish(task.display_id)
    finish_token = world.openclaw.token_for(task.session_key)
    await world.agent.report_failed(task.display_id, finish_token, "PR creation failed", key=None)
    await world.board.retry(task.display_id)
    assert await status_of(world, task.display_id) == TaskStatus.FINISHING
    assert "Open a pull request" in world.openclaw.last.message


async def test_cancelled_tasks_refuse_reports(world: World):
    task, _ = await world.propose.execute(Proposal(title="A"), Actor.YOU)
    await world.dispatcher.tick()
    token = world.openclaw.token_for(task.session_key)
    await world.board.cancel(task.display_id)
    with pytest.raises(Exception, match="cancelled"):
        await world.agent.report_progress(task.display_id, token, "still here", key=None)


async def test_finished_tasks_cannot_be_approved_again(world: World):
    task, _ = await world.propose.execute(ISSUE, Actor.OPENCLAW)
    await world.board.reject(task.display_id)
    with pytest.raises(InvalidMove):
        await world.board.approve(task.display_id)
