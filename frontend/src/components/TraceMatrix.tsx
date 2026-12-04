import type { TestCase, Traceability } from '../types';

export default function TraceMatrix({ trace, cases }: { trace: Traceability; cases: TestCase[] }) {
  const live = cases.filter((c) => c.status !== 'rejected');
  if (!trace.rows.length) return null;
  return (
    <div className="matrix-wrap">
      <table className="matrix">
        <caption className="sr-only">Acceptance criteria to test case traceability</caption>
        <thead>
          <tr>
            <th scope="col">Criterion</th>
            {live.map((c) => <th scope="col" key={c.id} title={c.title}>#{c.id}</th>)}
            <th scope="col">Covered</th>
          </tr>
        </thead>
        <tbody>
          {trace.rows.map((row) => (
            <tr key={row.criterion.id}>
              <th scope="row" title={row.criterion.text}>{row.criterion.id}</th>
              {live.map((c) => {
                const linked = row.case_ids.includes(c.id);
                const approved = row.approved_case_ids.includes(c.id);
                return (
                  <td key={c.id} className={approved ? 'hit approved' : linked ? 'hit' : ''}
                    aria-label={linked ? `${approved ? 'approved' : 'draft'} test #${c.id}` : undefined}>
                    {approved ? '●' : linked ? '○' : ''}
                  </td>
                );
              })}
              <td className={row.covered ? 'yes' : 'no'}>{row.covered ? 'Yes' : 'No'}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">● approved test · ○ draft. A criterion counts as covered once it has at least one approved test.</p>
    </div>
  );
}
