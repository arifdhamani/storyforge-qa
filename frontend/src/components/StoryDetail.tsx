import { useCallback, useEffect, useMemo, useState } from 'react';

import { api } from '../api';
import { coverageTone } from '../gherkin';
import type { Kind, Story, TestCase, Traceability } from '../types';
import TestCaseCard from './TestCaseCard';
import TraceMatrix from './TraceMatrix';

interface Props {
  storyId: number;
  onChanged: () => void;
  onDeleted: () => void;
}

const KINDS: Kind[] = ['positive', 'negative', 'boundary', 'security', 'accessibility'];

export default function StoryDetail({ storyId, onChanged, onDeleted }: Props) {
  const [story, setStory] = useState<Story | null>(null);
  const [trace, setTrace] = useState<Traceability | null>(null);
  const [engines, setEngines] = useState<string[]>(['rules']);
  const [engine, setEngine] = useState('auto');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ tone: 'ok' | 'error'; text: string } | null>(null);
  const [filter, setFilter] = useState<'all' | Kind | 'draft'>('all');
  const [editingAc, setEditingAc] = useState(false);
  const [acText, setAcText] = useState('');

  const load = useCallback(async () => {
    const [s, t] = await Promise.all([api.story(storyId), api.traceability(storyId)]);
    setStory(s);
    setTrace(t);
    setAcText(s.acceptance_criteria);
  }, [storyId]);

  useEffect(() => {
    load().catch((e) => setMessage({ tone: 'error', text: e.message }));
    api.engines().then((e) => setEngines(e.available)).catch(() => {});
  }, [load]);

  const visible = useMemo(() => {
    if (!story) return [];
    if (filter === 'all') return story.test_cases;
    if (filter === 'draft') return story.test_cases.filter((c) => c.status === 'draft');
    return story.test_cases.filter((c) => c.kind === filter);
  }, [story, filter]);

  async function run<T>(fn: () => Promise<T>, ok?: (r: T) => string) {
    setBusy(true);
    setMessage(null);
    try {
      const result = await fn();
      await load();
      onChanged();
      if (ok) setMessage({ tone: 'ok', text: ok(result) });
    } catch (e) {
      setMessage({ tone: 'error', text: (e as Error).message });
    } finally {
      setBusy(false);
    }
  }

  if (!story || !trace) return <p className="muted">Loading…</p>;

  const drafts = story.test_cases.filter((c) => c.status === 'draft').length;
  const tone = coverageTone(trace.coverage_pct);

  return (
    <div className="detail">
      <header className="detail-head">
        <div>
          <div className="muted small">{story.key ?? `Story #${story.id}`} · {story.priority} priority</div>
          <h1>{story.title}</h1>
          {story.description && <p className="desc">{story.description}</p>}
        </div>
        <div className={`coverage ${tone}`} aria-label={`Coverage ${trace.coverage_pct} percent`}>
          <strong>{trace.coverage_pct}%</strong>
          <span>AC coverage</span>
        </div>
      </header>

      <section className="card">
        <div className="section-head">
          <h2>Acceptance criteria</h2>
          <button onClick={() => setEditingAc(!editingAc)}>{editingAc ? 'Cancel' : 'Edit'}</button>
        </div>
        {editingAc ? (
          <>
            <label className="sr-only" htmlFor="ac-edit">Acceptance criteria</label>
            <textarea id="ac-edit" rows={8} value={acText} onChange={(e) => setAcText(e.target.value)} />
            <div className="actions">
              <button className="primary" disabled={busy}
                onClick={() => run(() => api.updateStory(story.id, { acceptance_criteria: acText }), () => 'Criteria saved').then(() => setEditingAc(false))}>
                Save criteria
              </button>
            </div>
          </>
        ) : (
          <ol className="criteria">
            {trace.rows.map((r) => (
              <li key={r.criterion.id}>
                <span className={`badge ac ${r.covered ? 'covered' : ''}`}>{r.criterion.id}</span>
                <span>{r.criterion.text}</span>
              </li>
            ))}
            {!trace.rows.length && <li className="muted">No criteria yet. Click Edit to add some.</li>}
          </ol>
        )}
      </section>

      <section className="card toolbar">
        <label htmlFor="engine">Generate with</label>
        <select id="engine" value={engine} onChange={(e) => setEngine(e.target.value)}>
          <option value="auto">auto ({engines.find((e) => e !== 'rules') ?? 'rules'})</option>
          {engines.map((e) => <option key={e} value={e}>{e === 'rules' ? 'rules (offline)' : e}</option>)}
        </select>
        <button className="primary" disabled={busy || !trace.rows.length}
          onClick={() => run(() => api.generate(story.id, engine),
            (r) => `${r.cases_created} new test cases from ${r.engine}${r.model ? ` (${r.model})` : ''}` +
              `${r.duplicates_skipped ? `, ${r.duplicates_skipped} duplicates skipped` : ''} in ${r.duration_ms} ms`)}>
          {busy ? 'Working…' : 'Generate test cases'}
        </button>
        {drafts > 0 && (
          <button disabled={busy} onClick={() => run(() => api.approveAll(story.id), () => `Approved ${drafts} drafts`)}>
            Approve all drafts ({drafts})
          </button>
        )}
        <span className="spacer" />
        <span className="muted small">Export:</span>
        <a className="button" href={api.exportUrl(story.id, 'feature')}>.feature</a>
        <a className="button" href={api.exportUrl(story.id, 'playwright')}>Playwright</a>
        <a className="button" href={api.exportUrl(story.id, 'xray-csv')}>Xray CSV</a>
      </section>

      {message && <div className={`alert ${message.tone === 'ok' ? 'success' : 'error'}`} role="status">{message.text}</div>}

      {trace.uncovered.length > 0 && story.test_cases.length > 0 && (
        <div className="alert warn">Not covered by an approved test yet: {trace.uncovered.join(', ')}</div>
      )}
      {trace.orphan_case_ids.length > 0 && (
        <div className="alert warn">Tests linked to criteria that no longer exist: {trace.orphan_case_ids.map((i) => `#${i}`).join(', ')}</div>
      )}

      {story.test_cases.length > 0 && (
        <section className="card">
          <h2>Traceability</h2>
          <TraceMatrix trace={trace} cases={story.test_cases} />
        </section>
      )}

      <section>
        <div className="section-head">
          <h2>Test cases ({story.test_cases.length})</h2>
          <div className="filters" role="group" aria-label="Filter test cases">
            {(['all', 'draft', ...KINDS] as const).map((k) => (
              <button key={k} className={filter === k ? 'on' : ''} aria-pressed={filter === k} onClick={() => setFilter(k)}>
                {k}{k !== 'all' && k !== 'draft' && trace.by_kind[k] ? ` ${trace.by_kind[k]}` : ''}
              </button>
            ))}
          </div>
        </div>
        <div className="cases">
          {visible.map((tc) => (
            <TestCaseCard key={tc.id} tc={tc}
              onUpdate={(patch: Partial<TestCase>) => run(() => api.updateCase(tc.id, patch))} />
          ))}
          {!visible.length && <p className="muted">Nothing here yet. Generate test cases from the acceptance criteria above.</p>}
        </div>
      </section>

      {story.runs.length > 0 && (
        <section className="card">
          <h2>Generation history</h2>
          <table className="runs">
            <thead><tr><th>When</th><th>Engine</th><th>Created</th><th>Skipped</th><th>Time</th><th>Result</th></tr></thead>
            <tbody>
              {story.runs.map((r) => (
                <tr key={r.id}>
                  <td>{new Date(r.created_at).toLocaleString()}</td>
                  <td>{r.engine}{r.model ? ` · ${r.model}` : ''}</td>
                  <td>{r.cases_created}</td>
                  <td>{r.duplicates_skipped}</td>
                  <td>{r.duration_ms} ms</td>
                  <td className={r.error ? 'no' : 'yes'}>{r.error ?? 'ok'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <div className="danger-zone">
        <button className="danger" onClick={() => {
          if (window.confirm(`Delete "${story.title}" and its ${story.test_cases.length} test cases?`)) {
            api.deleteStory(story.id).then(onDeleted);
          }
        }}>Delete story</button>
      </div>
    </div>
  );
}
