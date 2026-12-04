export type Kind = 'positive' | 'negative' | 'boundary' | 'security' | 'accessibility';
export type Status = 'draft' | 'approved' | 'rejected';
export type Priority = 'High' | 'Medium' | 'Low';

export interface Project { id: number; name: string; jira_key: string | null; story_count: number }

export interface StorySummary {
  id: number;
  project_id: number;
  key: string | null;
  title: string;
  priority: Priority;
  updated_at: string;
  criteria_count: number;
  case_count: number;
  approved_count: number;
  coverage_pct: number;
}

export interface Criterion { id: string; text: string }

export interface TestCase {
  id: number;
  story_id: number;
  title: string;
  kind: Kind;
  priority: Priority;
  ac_refs: string[];
  gherkin: string;
  status: Status;
  source: string;
  created_at: string;
}

export interface Run {
  id: number;
  engine: string;
  model: string | null;
  cases_created: number;
  duplicates_skipped: number;
  duration_ms: number;
  error: string | null;
  created_at: string;
}

export interface Story extends StorySummary {
  description: string;
  acceptance_criteria: string;
  criteria: Criterion[];
  test_cases: TestCase[];
  runs: Run[];
}

export interface TraceRow { criterion: Criterion; case_ids: number[]; approved_case_ids: number[]; covered: boolean }

export interface Traceability {
  story_id: number;
  rows: TraceRow[];
  coverage_pct: number;
  uncovered: string[];
  by_kind: Record<string, number>;
  orphan_case_ids: number[];
}
