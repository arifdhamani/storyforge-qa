import type { Project, Run, Story, StorySummary, TestCase, Traceability } from './types';

const BASE = import.meta.env.VITE_API_URL ?? '';

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { 'content-type': 'application/json', ...init.headers },
  });
  if (!res.ok) {
    let message = res.statusText;
    try {
      const body = await res.json();
      message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, message);
  }
  return (res.status === 204 ? undefined : await res.json()) as T;
}

const json = (method: string, body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export const api = {
  engines: () => request<{ available: string[]; default: string }>('/api/engines'),
  projects: () => request<Project[]>('/api/projects'),
  createProject: (name: string, jira_key?: string) => request<Project>('/api/projects', json('POST', { name, jira_key })),
  stories: (projectId: number) => request<StorySummary[]>(`/api/projects/${projectId}/stories`),
  story: (id: number) => request<Story>(`/api/stories/${id}`),
  createStory: (projectId: number, body: Partial<Story>) => request<Story>(`/api/projects/${projectId}/stories`, json('POST', body)),
  updateStory: (id: number, body: Partial<Story>) => request<Story>(`/api/stories/${id}`, json('PATCH', body)),
  deleteStory: (id: number) => request<void>(`/api/stories/${id}`, { method: 'DELETE' }),
  generate: (id: number, engine: string) => request<Run>(`/api/stories/${id}/generate`, json('POST', { engine })),
  approveAll: (id: number) => request<Story>(`/api/stories/${id}/test-cases/approve-all`, { method: 'POST' }),
  traceability: (id: number) => request<Traceability>(`/api/stories/${id}/traceability`),
  updateCase: (id: number, body: Partial<TestCase>) => request<TestCase>(`/api/test-cases/${id}`, json('PATCH', body)),
  exportUrl: (id: number, fmt: 'feature' | 'playwright' | 'xray-csv', drafts = false) =>
    `${BASE}/api/stories/${id}/export/${fmt}${drafts ? '?include_drafts=true' : ''}`,
};
