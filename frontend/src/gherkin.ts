export type GherkinToken = { kind: 'keyword' | 'table' | 'placeholder' | 'text'; text: string };

const KEYWORDS = /^(\s*)(Given|When|Then|And|But|Examples:)(?=\s|$)(.*)$/;

/** Split a Gherkin step block into tokens for highlighting. Kept pure so it's unit-testable. */
export function tokenizeLine(line: string): GherkinToken[] {
  if (line.trim().startsWith('|')) return [{ kind: 'table', text: line }];
  const m = KEYWORDS.exec(line);
  const tokens: GherkinToken[] = [];
  let rest = line;
  if (m) {
    tokens.push({ kind: 'text', text: m[1] }, { kind: 'keyword', text: m[2] });
    rest = m[3];
  }
  for (const part of rest.split(/(<[^>]+>)/)) {
    if (!part) continue;
    tokens.push({ kind: part.startsWith('<') && part.endsWith('>') ? 'placeholder' : 'text', text: part });
  }
  return tokens.filter((t) => t.text !== '');
}

export function coverageTone(pct: number): 'good' | 'warn' | 'bad' {
  if (pct >= 80) return 'good';
  if (pct >= 40) return 'warn';
  return 'bad';
}
