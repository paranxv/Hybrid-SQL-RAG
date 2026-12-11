export type IntentType = 'quantitative_sql' | 'qualitative_rag' | 'hybrid';
export type EvidenceType = 'sql' | 'rag' | 'hybrid';

export interface Claim {
  statement: string;
  evidence_type: EvidenceType;
  citations: string[];
}

export interface ResearchAnswer {
  summary: string;
  claims: Claim[];
  limitations: string[];
}

export interface ComputedMetric {
  label: string;
  ticker: string;
  metric_name: string;
  value: number;
  unit: string;
  formula: string;
}

export interface RagChunkResult {
  id: number;
  ticker: string;
  doc_type: string;
  fiscal_year: number;
  fiscal_quarter: string;
  section: string;
  content: string;
  accession_number: string;
  title: string;
  dense_rank: number | null;
  fts_rank: number | null;
  cosine_similarity: number;
  fts_score: number;
  rrf_score: number;
}

export interface TraceStep {
  node: string;
  status: 'completed' | 'retried' | 'skipped' | 'failed';
  duration_ms: number;
  summary: string;
}

export interface ResearchResponse {
  run_id: number | null;
  query: string;
  ticker_filter: string | null;
  intent: IntentType;
  route_reasoning: string;
  sql_query: string | null;
  sql_explanation: string | null;
  sql_results: Record<string, unknown>[];
  computed_metrics: ComputedMetric[];
  rag_results: RagChunkResult[];
  answer: ResearchAnswer;
  grounding_status: 'verified' | 'unverified';
  grounding_issues: string[];
  unverified_draft: ResearchAnswer | null;
  trace: TraceStep[];
  model_used: string;
  latency_ms: number;
}

export interface HealthInfo {
  status: string;
  database: string;
  primary_model: string;
  fast_model: string;
  embedding_model: string;
  metrics_count: number;
  chunks_count: number;
}

export interface Company {
  ticker: string;
  name: string;
  sector: string;
  cik: string;
  description: string;
}

export interface MetricRow {
  ticker: string;
  fiscal_year: number;
  fiscal_quarter: string;
  period_end: string;
  metric_name: string;
  value: number;
  unit: string;
  source_filing: string;
  accession_number: string;
}

export interface FilingItem {
  id: number;
  ticker: string;
  doc_type: string;
  fiscal_year: number;
  fiscal_quarter: string;
  filing_date: string;
  accession_number: string;
  title: string;
  chunk_count: number;
}

export interface RunHistoryItem {
  id: number;
  query: string;
  ticker_filter: string | null;
  intent: string;
  grounding_status: string;
  sql_rows_count: number;
  rag_chunks_count: number;
  model_used: string;
  latency_ms: number;
  created_at: string;
}

export interface DocumentIngestPayload {
  ticker: string;
  doc_type: '10-K' | '10-Q' | 'EARNINGS_CALL' | 'RESEARCH_NOTE';
  fiscal_year: number;
  fiscal_quarter: 'Q1' | 'Q2' | 'Q3' | 'Q4' | 'FY';
  title: string;
  section: string;
  content: string;
}

export interface DocumentIngestResponse {
  filing_id: number;
  accession_number: string;
  chunks_created: number;
  ticker: string;
  title: string;
}

export interface StreamEvent {
  type: 'started' | 'node_update' | 'completed' | 'error';
  node?: string;
  trace_step?: TraceStep;
  intent?: IntentType;
  result?: ResearchResponse;
  message?: string;
}
