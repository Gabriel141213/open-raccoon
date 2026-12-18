import { useCallback, useEffect, useState } from 'react';
import { api, SignedOut, type ServerStatus, type Task } from './api';
import { Logo } from './Logo';
import { Board } from './Board';
import { TaskPage } from './TaskPage';
import { Settings } from './Settings';
import { Login } from './Login';

export type Route = { view: 'board' } | { view: 'task'; id: string } | { view: 'settings' };

function routeFromPath(path: string): Route {
  const task = path.match(/^\/tasks\/(T-\d+)$/);
  if (task?.[1]) return { view: 'task', id: task[1] };
  if (path === '/settings') return { view: 'settings' };
  return { view: 'board' };
}

function pathOf(route: Route): string {
  if (route.view === 'task') return `/tasks/${route.id}`;
  return route.view === 'settings' ? '/settings' : '/';
}

export function App() {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  const [route, setRoute] = useState<Route>(() => routeFromPath(location.pathname));
  const [tasks, setTasks] = useState<Task[]>([]);
  const [status, setStatus] = useState<ServerStatus | null>(null);
  const [changed, setChanged] = useState(0);
  const [toast, setToast] = useState('');

  const go = useCallback((next: Route) => {
    history.pushState(null, '', pathOf(next));
    setRoute(next);
    window.scrollTo(0, 0);
  }, []);

  const say = useCallback((text: string) => {
    setToast(text);
    window.setTimeout(() => setToast(''), 3500);
  }, []);

  const refresh = useCallback(async () => {
    try {
      const [list, current] = await Promise.all([api.tasks(), api.status()]);
      setTasks(list);
      setStatus(current);
      setSignedIn(true);
    } catch (error) {
      if (error instanceof SignedOut) setSignedIn(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const onPop = () => setRoute(routeFromPath(location.pathname));
    addEventListener('popstate', onPop);
    return () => removeEventListener('popstate', onPop);
  }, [refresh]);

  // Live updates: the server names the task that changed; the screens reload what they show.
  useEffect(() => {
    if (!signedIn) return;
    const stream = new EventSource('/api/stream');
    stream.addEventListener('task', () => {
      setChanged((n) => n + 1);
      void refresh();
    });
    const poll = window.setInterval(() => void refresh(), 30000);
    return () => {
      stream.close();
      window.clearInterval(poll);
    };
  }, [signedIn, refresh]);

  const run = useCallback(
    async (action: () => Promise<unknown>, done?: string) => {
      try {
        await action();
        if (done) say(done);
        await refresh();
        setChanged((n) => n + 1);
      } catch (error) {
        if (error instanceof SignedOut) setSignedIn(false);
        else say((error as Error).message);
      }
    },
    [refresh, say],
  );

  if (signedIn === null) return null;
  if (!signedIn) return <Login onSignedIn={() => void refresh()} />;

  const waiting = tasks.filter((t) => t.status === 'backlog' || t.status === 'ready' || t.status === 'stuck').length;
  const current = route.view === 'task' ? 'board' : route.view;

  return (
    <div className="shell">
      <nav className="side" aria-label="Main">
        <div className="brand">
          <Logo />
          <span className="t">Open Raccoon</span>
        </div>
        <button aria-current={current === 'board' ? 'page' : undefined} onClick={() => go({ view: 'board' })}>
          Board{waiting > 0 && <span className="badge">{waiting}</span>}
        </button>
        <button aria-current={current === 'settings' ? 'page' : undefined} onClick={() => go({ view: 'settings' })}>
          Settings
        </button>
        <div className="engine">
          <b>Slots</b>
          {status ? `${status.slots_used} of ${status.slots_max} working` : '…'}
          <b style={{ marginTop: 10 }}>Stuck after</b>
          {status ? `${status.stuck_after_minutes} min without reports` : '…'}
          <br />
          <button className="link out" onClick={() => void api.signOut().then(() => setSignedIn(false))}>
            Sign out
          </button>
        </div>
      </nav>
      <main>
        {route.view === 'board' && <Board tasks={tasks} go={go} run={run} />}
        {route.view === 'task' && <TaskPage id={route.id} changed={changed} go={go} run={run} status={status} />}
        {route.view === 'settings' && <Settings status={status} run={run} />}
      </main>
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}
