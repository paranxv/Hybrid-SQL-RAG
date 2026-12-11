import type {
  Company,
  DocumentIngestPayload,
  DocumentIngestResponse,
  FilingItem,
  HealthInfo,
  MetricRow,
  ResearchResponse,
  RunHistoryItem,
  StreamEvent,
} from './types';

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, init);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => requestJson<HealthInfo>('/api/health'),
  companies: () => requestJson<Company[]>('/api/companies'),
  metrics: (params: { ticker?: string; metric_name?: string; fiscal_year?: number }) => {
    const qs = new URLSearchParams();
    if (params.ticker) qs.set('ticker', params.ticker);
    if (params.metric_name) qs.set('metric_name', params.metric_name);
    if (params.fiscal_year) qs.set('fiscal_year', String(params.fiscal_year));
    const q = qs.toString();
    return requestJson<MetricRow[]>(`/api/metrics${q ? `?${q}` : ''}`);
  },
  filings: (ticker?: string) =>
    requestJson<FilingItem[]>(`/api/filings${ticker ? `?ticker=${encodeURIComponent(ticker)}` : ''}`),
  filingChunks: (filingId: number) =>
    requestJson<Array<{ id: number; chunk_index: number; section: string; content: string }>>(
      `/api/filings/${filingId}/chunks`
    ),
  ingestDocument: (payload: DocumentIngestPayload) =>
    requestJson<DocumentIngestResponse>('/api/documents/ingest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  history: () => requestJson<RunHistoryItem[]>('/api/history'),
  runResearch: (query: string, tickerFilter: string | null) =>
    requestJson<ResearchResponse>('/api/research', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, ticker_filter: tickerFilter }),
    }),
  streamResearch: async (
    query: string,
    tickerFilter: string | null,
    onEvent: (event: StreamEvent) => void
  ): Promise<ResearchResponse> => {
    const res = await fetch(`${API_BASE}/api/research/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, ticker_filter: tickerFilter }),
    });
    if (!res.ok || !res.body) {
      const text = await res.text();
      throw new Error(text || `HTTP ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let finalResult: ResearchResponse | null = null;

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split('\n\n');
      buffer = parts.pop() ?? '';

      for (const part of parts) {
        const lines = part.split('\n').filter((l) => l.startsWith('data: '));
        for (const line of lines) {
          const payload = JSON.parse(line.slice(6)) as StreamEvent;
          onEvent(payload);
          if (payload.type === 'completed' && payload.result) {
            finalResult = payload.result;
          } else if (payload.type === 'error') {
            throw new Error(payload.message || 'Streaming research failed');
          }
        }
      }
    }

    if (!finalResult) {
      throw new Error('Stream ended without a final research result');
    }
    return finalResult;
  },
};
