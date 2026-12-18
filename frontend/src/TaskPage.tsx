import { useEffect, useState, type FormEvent } from 'react';
import { api, type ServerStatus, type Task, type TaskEvent } from './api';
import type { Route } from './App';
import { ACTOR, ago, clockTime, statusLine } from './format';

type Run = (action: () => Promise<unknown>, done?: string) => Promise<void>;

const STEPS = ['Proposed', 'Approved', 'Working', 'Ready', 'Finished'] as const;
const REACHED: Record<Task['status'], number> = {
  backlog: 0, stack: 1, working: 2, ready: 3, finishing: 3, done: 4, stuck: 2, rejected: 0, cancelled: 0,
};

function Steps({ task }: { task: Task }) {
  const reached = task.status === 'stuck' && task.stuck_from === 'finish' ? 3 : REACHED[task.status];
  return (
    <ol className="steps">
      {STEPS.map((label, i) => {
        const stuckHere = task.status === 'stuck' && i === reached + 1;
        const yours = (task.status === 'backlog' && i === 1) || (task.status === 'ready' && i === 4);
        const tone = stuckHere ? 'bad' : yours ? 'you' : i <= reached ? 'on' : '';
        return (
          <li key={label} className={tone}>
            <b>{label}</b>
          </li>
        );
      })}
    </ol>
  );
}

function Actions({ task, run }: { task: Task; run: Run }) {
  const act = (action: Parameters<typeof api.act>[1], done: string) => () => void run(() => api.act(task.id, action), done);
  const closed = ['done', 'rejected', 'cancelled'].includes(task.status);
  return (
    <div className="row">
      {task.status === 'backlog' && <button className="b p" onClick={act('approve', 'Approved')}>Approve</button>}
      {task.status === 'backlog' && <button className="b" onClick={act('reject', 'Rejected')}>Reject</button>}
      {task.status === 'ready' && (
        <button className="b p" onClick={act('approve-finish', 'Sent to OpenClaw: do the final action')}>Approve and finish</button>
      )}
      {task.status === 'stuck' && <button className="b p" onClick={act('retry', 'Retried')}>Retry</button>}
      {!closed && <button className="b danger" onClick={act('cancel', 'Cancelled')}>Cancel</button>}
    </div>
  );
}

export function TaskPage({ id, changed, go, run, status }: {
  id: string; changed: number; go: (r: Route) => void; run: Run; status: ServerStatus | null;
}) {
  const [data, setData] = useState<{ task: Task; events: TaskEvent[] } | null>(null);
  const [error, setError] = useState('');
  const [note, setNote] = useState('');

  useEffect(() => {
    api.task(id).then(setData, (e: Error) => setError(e.message));
  }, [id, changed]);

  if (error) return <p className="alert">{error}</p>;
  if (!data) return <p className="g">Loading…</p>;
  const { task, events } = data;
  const line = statusLine(task);
  const notes = events.filter((e) => e.kind === 'note');

  const sendBack = async (event: FormEvent) => {
    event.preventDefault();
    if (!note.trim()) return;
    await run(() => api.sendBack(task.id, note.trim()), 'Sent back to the top of the stack with your note');
    setNote('');
  };

  return (
    <>
      <div className="top">
        <div>
          <button className="link s" onClick={() => go({ view: 'board' })}>Back to board</button>
          <h1 style={{ marginTop: 6 }}>{task.title}</h1>
          <p className="mono s g">
            {task.id}, {task.source}{task.repository ? `, ${task.repository}` : ''}
          </p>
        </div>
        <Actions task={task} run={run} />
      </div>
      <Steps task={task} />
      {task.status === 'stuck' && (
        <p className="alert">
          Stuck in the {task.stuck_from ?? 'work'} run: {task.stuck_reason}. Nothing retries on its own.
        </p>
      )}
      <div className="two">
        <div className="col">
          <section className="panel">
            <h2>Result</h2>
            {task.result_summary ? <p className="pre">{task.result_summary}</p> : <p className="g">No result yet.</p>}
            <div className="pair">
              <div><span className="s g">Branch</span><p className="mono">{task.result_branch ?? '—'}</p></div>
              <div>
                <span className="s g">Final link</span>
                <p>{task.final_link ? <a href={task.final_link} target="_blank" rel="noreferrer noopener">{task.final_link}</a> : '—'}</p>
              </div>
            </div>
            {task.result_links.length > 0 && (
              <ul>{task.result_links.map((l) => <li key={l}><a href={l} target="_blank" rel="noreferrer noopener">{l}</a></li>)}</ul>
            )}
            <p className="s g">As reported by OpenClaw. Open Raccoon does not check it.</p>
          </section>
          <section className="panel">
            <h2>Updates</h2>
            <ol className="log">
              {events.map((e, i) => (
                <li key={i} className={e.kind === 'refused_update' ? 'refused' : ''}>
                  <span className="mono s g">{clockTime(e.at)}</span>
                  <b>{ACTOR[e.actor]}</b>
                  <span className="pre">{e.text}</span>
                </li>
              ))}
            </ol>
          </section>
          {task.description && (
            <section className="panel">
              <h2>Description</h2>
              <p className="pre">{task.description}</p>
              {task.source_ref && <p className="s g">From {task.source_ref}</p>}
            </section>
          )}
        </div>
        <div className="col">
          <section className="panel">
            <h2>Run</h2>
            <div className="pair">
              <div><span className="s g">Status</span><p className={`st ${line.tone}`}>{line.text}</p></div>
              <div><span className="s g">Session</span><p className="mono">{task.session_key}</p></div>
              <div><span className="s g">Run</span><p>{task.run_number ? `${task.run_number}, ${task.run_phase}` : 'Not started'}</p></div>
              <div><span className="s g">Last report</span><p>{ago(task.last_report_at) || '—'}</p></div>
            </div>
            {status && <p className="s g">Marked stuck after {status.stuck_after_minutes} minutes without reports.</p>}
          </section>
          <section className="panel">
            <div>
              <h2>Notes to OpenClaw</h2>
              <span className="s g">Sending a note puts the task back at the top of the stack. It goes into the next run.</span>
            </div>
            {notes.map((n, i) => <div key={i} className="note pre">{n.text}</div>)}
            <form className="col" onSubmit={(e) => void sendBack(e)}>
              <textarea
                rows={3}
                aria-label="Your note"
                placeholder={task.status === 'ready' ? 'What should change?' : 'You can send notes when the task is ready'}
                disabled={task.status !== 'ready'}
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button className="b p" disabled={task.status !== 'ready' || !note.trim()}>Send back with note</button>
            </form>
          </section>
        </div>
      </div>
    </>
  );
}
