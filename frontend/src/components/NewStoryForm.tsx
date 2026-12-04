import { useState } from 'react';

import { api } from '../api';
import type { Priority, Story } from '../types';

interface Props {
  projectId: number;
  onCreated: (story: Story) => void;
  onCancel: () => void;
}

const EXAMPLE = `AC1: Given a signed-in customer When they update their mailing address Then the new address is saved
AC2: Postal code is required
AC3: Address line 1 can be up to 60 characters`;

export default function NewStoryForm({ projectId, onCreated, onCancel }: Props) {
  const [form, setForm] = useState({ key: '', title: '', description: '', acceptance_criteria: '', priority: 'Medium' as Priority });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (field: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm({ ...form, [field]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      onCreated(await api.createStory(projectId, { ...form, key: form.key || null }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h1>New user story</h1>
      <div className="row">
        <div style={{ flex: 1 }}>
          <label htmlFor="key">Jira key</label>
          <input id="key" value={form.key} onChange={set('key')} placeholder="PAY-123" />
        </div>
        <div style={{ flex: 1 }}>
          <label htmlFor="priority">Priority</label>
          <select id="priority" value={form.priority} onChange={set('priority')}>
            <option>High</option><option>Medium</option><option>Low</option>
          </select>
        </div>
      </div>
      <label htmlFor="title">Title</label>
      <input id="title" value={form.title} onChange={set('title')} required minLength={3} />
      <label htmlFor="description">Description</label>
      <textarea id="description" rows={3} value={form.description} onChange={set('description')}
        placeholder="As a … I want … so that …" />
      <label htmlFor="ac">Acceptance criteria</label>
      <textarea id="ac" rows={7} value={form.acceptance_criteria} onChange={set('acceptance_criteria')} placeholder={EXAMPLE} />
      <p className="muted small">One per line. "AC1:", numbered lists, bullets and Given/When/Then blocks all work.</p>
      {error && <div className="alert error" role="alert">{error}</div>}
      <div className="actions">
        <button type="button" onClick={onCancel}>Cancel</button>
        <button type="submit" className="primary" disabled={saving}>{saving ? 'Saving…' : 'Create story'}</button>
      </div>
    </form>
  );
}
