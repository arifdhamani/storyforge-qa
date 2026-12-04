import { describe, expect, it } from 'vitest';

import { coverageTone, tokenizeLine } from './gherkin';

describe('tokenizeLine', () => {
  it('splits keyword and placeholders', () => {
    expect(tokenizeLine('When the user enters <value>')).toEqual([
      { kind: 'keyword', text: 'When' },
      { kind: 'text', text: ' the user enters ' },
      { kind: 'placeholder', text: '<value>' },
    ]);
  });

  it('treats pipe rows as table', () => {
    expect(tokenizeLine('  | $0.01 | accepted |')).toEqual([{ kind: 'table', text: '  | $0.01 | accepted |' }]);
  });

  it('highlights Examples:', () => {
    expect(tokenizeLine('Examples:')).toEqual([{ kind: 'keyword', text: 'Examples:' }]);
  });

  it('keeps leading indentation', () => {
    expect(tokenizeLine('  And x')[0]).toEqual({ kind: 'text', text: '  ' });
  });
});

describe('coverageTone', () => {
  it.each([[100, 'good'], [80, 'good'], [50, 'warn'], [0, 'bad']] as const)('%i%% -> %s', (pct, tone) => {
    expect(coverageTone(pct)).toBe(tone);
  });
});
