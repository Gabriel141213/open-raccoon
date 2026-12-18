import { useState, type FormEvent } from 'react';
import { api, type Task } from './api';
import type { Route } from './App';
import { statusLine } from './format';

type Run = (action: () => Promise<unknown>, done?: string) => Promise<void>;

function Card({ task, go, tone = '' }: { task: Task; go: (r: Route) => void; tone?: '' | 'w' | 'x' }) {
  const line = statusLine(task);
  return (
    <article className={`card ${tone}`}>
      <div className="m">
        <span className="mono">{task.id}</span>
        <span>{task.source}</span>
      </div>
      <button className="link" onClick={() => go({ view: 'task', id: task.id })}>
        {task.title}
      </button>
      {task.repository && <span className="mono s g">{task.repository}</span>}
      <span className={`st ${line.tone}`}>{line.text}</span>
    </article>
  );
}

function Lane({ title, note, tasks, go, tone }: {
  title: string; note: string; tasks: Task[]; go: (r: Route) => void; tone?: 'w' | 'x';
}) {
  return (
    <section className="lane">
      <header>
        <h2>{title}</h2>
        <span className="s g">{note}</span>
      </header>
      {tasks.length ? tasks.map((t) => <Card key={t.id} task={t} go={go} tone={tone} />) : <p className="empty">None</p>}
    </section>
  );
}

export function Board({ tasks, go, run }: { tasks: Task[]; go: (r: Route) => void; run: Run }) {
  const [title, setTitle] = useState('');
  const byStatus = (...statuses: Task['status'][]) => tasks.filter((t) => statuses.includes(t.status));
  const backlog = byStatus('backlog');
  const stack = byStatus('stack').sort((a, b) => a.position - b.position);
  const newestFirst = (list: Task[]) => list.sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  const done = newestFirst(byStatus('done')).slice(0, 15);
  const waiting = backlog.length + byStatus('ready', 'stuck').length;

  const add = async (event: FormEvent) => {
    event.preventDefault();
    if (title.trim().length < 3) return;
    await run(() => api.add(title.trim()), 'Added to the stack');
    setTitle('');
  };

  return (
    <>
      <div className="top">
        <div>
          <h1>Board</h1>
          <p className="g">{waiting === 1 ? '1 item waits for you' : `${waiting} items wait for you`}</p>
        </div>
      </div>
      <div className="board">
        <div className="left">
          <section className="pile">
            <div>
              <h2>Backlog</h2>
              <span className="s g">Proposed by OpenClaw. Nothing runs until you approve.</span>
            </div>
            {backlog.map((t) => (
              <article className="card w" key={t.id}>
                <div className="m">
                  <span className="mono">{t.id}</span>
                  <span>{t.source}</span>
                </div>
                <button className="link" onClick={() => go({ view: 'task', id: t.id })}>{t.title}</button>
                {t.repository && <span className="mono s g">{t.repository}</span>}
                <div className="row">
                  <button className="b p" onClick={() => void run(() => api.act(t.id, 'approve'), 'Approved. Added to the stack.')}>
                    Approve
                  </button>
                  <button className="b" onClick={() => void run(() => api.act(t.id, 'reject'), 'Rejected')}>
                    Reject
                  </button>
                </div>
              </article>
            ))}
            {!backlog.length && <p className="empty">Nothing to approve.</p>}
          </section>
          <section className="pile">
            <div>
              <h2>Stack</h2>
              <span className="s g">The top task starts when a slot is free.</span>
            </div>
            {stack.map((t, i) => (
              <article className="card q" key={t.id}>
                <span className="num">{i + 1}</span>
                <div>
                  <button className="link" onClick={() => go({ view: 'task', id: t.id })}>{t.title}</button>
                  <br />
                  <span className="s g">{t.source}{t.repository ? `, ${t.repository}` : ''}</span>
                </div>
                <button
                  className="ic"
                  aria-label={`Move up: ${t.title}`}
                  disabled={i === 0}
                  onClick={() => void run(() => api.moveAbove(t.id, stack[i - 1]!.id))}
                >
                  <svg aria-hidden="true" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.8">
                    <path d="M8 13V3M4 7l4-4 4 4" />
                  </svg>
                </button>
              </article>
            ))}
            {!stack.length && <p className="empty">The stack is empty.</p>}
            <form className="row" onSubmit={(e) => void add(e)}>
              <input
                aria-label="New task"
                placeholder="Describe a task"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                style={{ flex: '1 1 140px', width: 'auto' }}
              />
              <button className="b" disabled={title.trim().length < 3}>Add</button>
            </form>
          </section>
        </div>
        <div className="lanes">
          <Lane title="Working" note="Working or finishing" tasks={byStatus('working', 'finishing')} go={go} />
          <Lane title="Ready" note="Approve to finish" tasks={byStatus('ready')} go={go} tone="w" />
          <Lane title="Stuck" note="Waits for you" tasks={byStatus('stuck')} go={go} tone="x" />
          <Lane title="Done" note="Latest 15" tasks={done} go={go} />
        </div>
      </div>
    </>
  );
}
