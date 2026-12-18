import { useEffect, useState } from 'react';
import { api, type FinalAction, type ServerStatus, type Source } from './api';
import { FINAL_ACTION } from './format';

type Run = (action: () => Promise<unknown>, done?: string) => Promise<void>;

function SourceRow({ source, run }: { source: Source; run: Run }) {
  const [draft, setDraft] = useState(source);
  const changed = JSON.stringify(draft) !== JSON.stringify(source);
  const id = source.name.replace(/\W+/g, '-');
  return (
    <tr>
      <td><b>{source.name}</b></td>
      <td>
        <label className="ck">
          <input type="checkbox" checked={draft.approve_start} onChange={(e) => setDraft({ ...draft, approve_start: e.target.checked })} />
          <span>Ask me before work starts</span>
        </label>
        <label className="ck">
          <input type="checkbox" checked={draft.approve_finish} onChange={(e) => setDraft({ ...draft, approve_finish: e.target.checked })} />
          <span>Ask me before the final action</span>
        </label>
      </td>
      <td>
        <select id={`fa-${id}`} aria-label={`Final action for ${source.name}`} value={draft.final_action}
          onChange={(e) => setDraft({ ...draft, final_action: e.target.value as FinalAction })}>
          {Object.entries(FINAL_ACTION).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </td>
      <td>
        <button className="b p" disabled={!changed} onClick={() => void run(() => api.saveSource(draft), `${source.name} saved`)}>
          Save
        </button>
      </td>
    </tr>
  );
}

export function Settings({ status, run }: { status: ServerStatus | null; run: Run }) {
  const [sources, setSources] = useState<Source[] | null>(null);
  useEffect(() => {
    api.sources().then(setSources, () => setSources([]));
  }, []);

  return (
    <>
      <div className="top">
        <div>
          <h1>Settings</h1>
          <p className="g">Sources, and how Open Raccoon and OpenClaw reach each other</p>
        </div>
      </div>
      <section className="panel">
        <div>
          <h2>Sources</h2>
          <span className="s g">A source appears the first time OpenClaw proposes from it. Its schedule and prompt live in OpenClaw.</span>
        </div>
        {sources === null ? <p className="g">Loading…</p> : sources.length === 0 ? (
          <p className="empty">No sources yet.</p>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table>
              <thead><tr><th>Source</th><th>Approvals</th><th>Final action</th><th /></tr></thead>
              <tbody>{sources.map((s) => <SourceRow key={s.name} source={s} run={run} />)}</tbody>
            </table>
          </div>
        )}
      </section>
      <div className="two">
        <section className="panel">
          <h2>OpenClaw</h2>
          <div className="pair">
            <div><span className="s g">Webhook</span><p className="mono" style={{ overflowWrap: 'anywhere' }}>{status?.openclaw_hook_url}</p></div>
            <div><span className="s g">Agent</span><p className="mono">{status?.openclaw_agent_id}</p></div>
          </div>
          <div>
            <span className="s g">Give OpenClaw this MCP address, with the MCP_TOKEN as a bearer header</span>
            <p className="mono">{status?.mcp_url}</p>
          </div>
          <p className="s g">These come from the server's environment variables.</p>
        </section>
        <section className="panel">
          <h2>Limits</h2>
          <div className="pair">
            <div><span className="s g">Tasks at once</span><p>{status?.slots_max}</p></div>
            <div><span className="s g">Stuck after</span><p>{status?.stuck_after_minutes} min without reports</p></div>
          </div>
          <p className="s g">Stuck tasks are never retried automatically.</p>
        </section>
      </div>
    </>
  );
}
