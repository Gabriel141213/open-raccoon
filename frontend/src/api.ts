export type Status =
  | 'backlog' | 'stack' | 'working' | 'ready' | 'finishing' | 'done' | 'stuck' | 'rejected' | 'cancelled';

export interface Task {
  id: string;
  title: string;
  description: string;
  source: string;
  source_ref: string | null;
  repository: string | null;
  status: Status;
  position: number;
  session_key: string;
  run_number: number | null;
  run_phase: 'work' | 'finish' | null;
  run_started_at: string | null;
  last_report_at: string | null;
  stuck_from: 'work' | 'finish' | null;
  stuck_reason: string | null;
  result_summary: string | null;
  result_branch: string | null;
  result_links: string[];
  final_link: string | null;
  created_at: string;
  updated_at: string;
}

export interface TaskEvent { kind: string; actor: 'you' | 'openclaw' | 'open_raccoon'; text: string; at: string }
export type FinalAction = 'open_pull_request' | 'comment_on_source' | 'write_report';
export interface Source { name: string; approve_start: boolean; approve_finish: boolean; final_action: FinalAction }
export interface ServerStatus {
  slots_used: number;
  slots_max: number;
  stuck_after_minutes: number;
  openclaw_hook_url: string;
  openclaw_agent_id: string;
  mcp_url: string;
}

export class SignedOut extends Error {}

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  const response = await fetch(url, {
    method,
    credentials: 'same-origin',
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 401 && url !== '/api/session') throw new SignedOut();
  const data = (await response.json().catch(() => ({}))) as { detail?: unknown };
  if (!response.ok) {
    const detail = typeof data.detail === 'string' ? data.detail : `Request failed (${response.status})`;
    throw new Error(detail);
  }
  return data as T;
}

const path = (id: string) => `/api/tasks/${encodeURIComponent(id)}`;

export const api = {
  signIn: (token: string) => call<{ ok: boolean }>('POST', '/api/session', { token }),
  signOut: () => call<{ ok: boolean }>('DELETE', '/api/session'),
  session: () => call<{ ok: boolean }>('GET', '/api/session'),
  tasks: () => call<Task[]>('GET', '/api/tasks'),
  task: (id: string) => call<{ task: Task; events: TaskEvent[] }>('GET', path(id)),
  add: (title: string) => call<Task>('POST', '/api/tasks', { title }),
  act: (id: string, action: 'approve' | 'reject' | 'approve-finish' | 'retry' | 'cancel') =>
    call<Task>('POST', `${path(id)}/${action}`),
  sendBack: (id: string, note: string) => call<Task>('POST', `${path(id)}/send-back`, { note }),
  moveAbove: (id: string, beforeId: string) => call<Task>('POST', `${path(id)}/reorder`, { before_id: beforeId }),
  sources: () => call<Source[]>('GET', '/api/sources'),
  saveSource: (s: Source) =>
    call<Source>('PUT', `/api/sources/${encodeURIComponent(s.name)}`, {
      approve_start: s.approve_start,
      approve_finish: s.approve_finish,
      final_action: s.final_action,
    }),
  status: () => call<ServerStatus>('GET', '/api/status'),
};
