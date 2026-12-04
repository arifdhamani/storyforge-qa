import { useState } from 'react';

import type { Status, TestCase } from '../types';
import Gherkin from './Gherkin';

interface Props {
  tc: TestCase;
  onUpdate: (patch: Partial<TestCase>) => Promise<void>;
}

export default function TestCaseCard({ tc, onUpdate }: Props) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState({ title: tc.title, gherkin: tc.gherkin });

  const setStatus = (status: Status) => onUpdate({ status });

  return (
    <article className={`case ${tc.status}`} aria-label={tc.title}>
      <header>
        <span className={`badge kind-${tc.kind}`}>{tc.kind}</span>
        {tc.ac_refs.map((r) => <span key={r} className="badge ac">{r}</span>)}
        <span className={`badge prio-${tc.priority.toLowerCase()}`}>{tc.priority}</span>
        <span className="spacer" />
        <span className="muted small">#{tc.id} · {tc.source}</span>
      </header>

      {editing ? (
        <div className="edit">
          <label className="sr-only" htmlFor={`t-${tc.id}`}>Title</label>
          <input id={`t-${tc.id}`} value={draft.title} onChange={(e) => setDraft({ ...draft, title: e.target.value })} />
          <label className="sr-only" htmlFor={`g-${tc.id}`}>Steps</label>
          <textarea id={`g-${tc.id}`} rows={Math.max(4, draft.gherkin.split('\n').length + 1)} value={draft.gherkin}
            onChange={(e) => setDraft({ ...draft, gherkin: e.target.value })} className="mono" />
          <div className="actions">
            <button onClick={() => { setDraft({ title: tc.title, gherkin: tc.gherkin }); setEditing(false); }}>Cancel</button>
            <button className="primary" onClick={async () => { await onUpdate(draft); setEditing(false); }}>Save</button>
          </div>
        </div>
      ) : (
        <>
          <h3>{tc.title}</h3>
          <Gherkin text={tc.gherkin} />
        </>
      )}

      {!editing && (
        <footer>
          <span className={`status ${tc.status}`}>{tc.status}</span>
          <span className="spacer" />
          <button onClick={() => setEditing(true)}>Edit</button>
          {tc.status !== 'rejected' && <button onClick={() => setStatus('rejected')}>Reject</button>}
          {tc.status !== 'draft' && <button onClick={() => setStatus('draft')}>Back to draft</button>}
          {tc.status !== 'approved' && <button className="primary" onClick={() => setStatus('approved')}>Approve</button>}
        </footer>
      )}
    </article>
  );
}
