import { tokenizeLine } from '../gherkin';

export default function Gherkin({ text }: { text: string }) {
  return (
    <pre className="gherkin">
      {text.split('\n').map((line, i) => (
        <div key={i}>
          {tokenizeLine(line).map((t, j) => <span key={j} className={`g-${t.kind}`}>{t.text}</span>)}
        </div>
      ))}
    </pre>
  );
}
