import { coverageTone } from '../gherkin';
import type { StorySummary } from '../types';

interface Props {
  stories: StorySummary[];
  selected: number | null;
  onSelect: (id: number) => void;
}

export default function StoryList({ stories, selected, onSelect }: Props) {
  if (!stories.length) return <p className="muted small">No stories yet.</p>;
  return (
    <nav aria-label="Stories">
      <ul className="story-list">
        {stories.map((s) => (
          <li key={s.id}>
            <button className={`story-item ${s.id === selected ? 'active' : ''}`} onClick={() => onSelect(s.id)}
              aria-current={s.id === selected ? 'page' : undefined}>
              <span className="story-key">{s.key ?? `#${s.id}`}</span>
              <span className="story-title">{s.title}</span>
              <span className="story-meta">
                <span className={`bar ${coverageTone(s.coverage_pct)}`} aria-hidden="true">
                  <span style={{ width: `${s.coverage_pct}%` }} />
                </span>
                {s.coverage_pct}% · {s.approved_count}/{s.case_count} approved
              </span>
            </button>
          </li>
        ))}
      </ul>
    </nav>
  );
}
