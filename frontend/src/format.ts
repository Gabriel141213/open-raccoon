import type { Task } from './api';

export function ago(iso: string | null, now = Date.now()): string {
  if (!iso) return '';
  const seconds = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (seconds < 60) return 'just now';
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

export function clockTime(iso: string): string {
  return new Date(iso).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' });
}

export const ACTOR = { you: 'You', openclaw: 'OpenClaw', open_raccoon: 'Open Raccoon' } as const;

export const FINAL_ACTION = {
  open_pull_request: 'Open a pull request',
  comment_on_source: 'Comment on the source',
  write_report: 'Write a report',
} as const;

/** One line saying where the task stands, and its tone on the card. */
export function statusLine(task: Task): { text: string; tone: '' | 'o' | 'k' | 'r' | 'n' } {
  switch (task.status) {
    case 'backlog': return { text: 'Waiting for your approval', tone: 'o' };
    case 'stack': return { text: 'Waiting for a free slot', tone: 'n' };
    case 'working': return { text: `Working, last report ${ago(task.last_report_at)}`, tone: '' };
    case 'ready': return { text: 'Ready: approve to finish', tone: 'o' };
    case 'finishing': return { text: `Doing the final action, ${ago(task.last_report_at)}`, tone: '' };
    case 'done': return { text: task.final_link ? 'Done' : 'Done, no link', tone: 'k' };
    case 'stuck': return { text: task.stuck_reason ?? 'Stuck', tone: 'r' };
    case 'rejected': return { text: 'Rejected', tone: 'n' };
    case 'cancelled': return { text: 'Cancelled', tone: 'n' };
  }
}
