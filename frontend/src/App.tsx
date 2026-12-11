import React, { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  CheckCircle2,
  Database,
  FilePlus2,
  History,
  Layers,
  Loader2,
  Play,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Terminal,
} from 'lucide-react';
import { api } from './api';
import { LangGraphPipeline } from './components/LangGraphPipeline';
import { MetricsChart } from './components/MetricsChart';
import type {
  Company,
  DocumentIngestPayload,
  FilingItem,
  HealthInfo,
  IntentType,
  MetricRow,
  ResearchResponse,
  RunHistoryItem,
  TraceStep,
} from './types';

type Tab = 'research' | 'metrics' | 'filings' | 'history';

const SAMPLE_QUERIES: Array<{ tag: string; color: string; ticker: string | null; query: string }> = [
  {
    tag: 'Hybrid SQL + RAG',
    color: 'pill-purple',
    ticker: 'NVDA',
    query:
      'Compare NVIDIA FY2025 vs FY2024 total revenue and Q4 gross margin change in bps, and explain what management cited for the Blackwell transition.',
  },
  {
    tag: 'Quantitative SQL',
    color: 'pill-blue',
    ticker: null,
    query:
      'Compare AAPL, MSFT, and NVDA cumulative free cash flow and operating margin expansion across FY2024 and FY2025.',
  },
  {
    tag: 'Qualitative RAG',
    color: 'pill-green',
    ticker: 'AAPL',
    query:
      'What regulatory, Greater China, and supply chain risks did Apple disclose in its filings, and how does Private Cloud Compute fit its AI strategy?',
  },
  {
    tag: 'Hybrid SQL + RAG',
    color: 'pill-purple',
    ticker: 'MSFT',
    query:
      'Quantify Microsoft capex growth from FY2024 to FY2025 and summarize management commentary on Azure AI capacity constraints and long-lived assets.',
  },
];

function intentBadgeClass(intent?: IntentType | string): string {
  if (intent === 'quantitative_sql') return 'pill pill-blue';
  if (intent === 'qualitative_rag') return 'pill pill-green';
  return 'pill pill-purple';
}

export default function App() {
  const [tab, setTab] = useState<Tab>('research');
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);

  // Research state
  const [query, setQuery] = useState(SAMPLE_QUERIES[0].query);
  const [tickerFilter, setTickerFilter] = useState<string | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [activeNode, setActiveNode] = useState<string | null>(null);
  const [liveTrace, setLiveTrace] = useState<TraceStep[]>([]);
  const [liveIntent, setLiveIntent] = useState<IntentType | undefined>(undefined);
  const [result, setResult] = useState<ResearchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showUnverified, setShowUnverified] = useState(false);

  // Metrics explorer state
  const [metricsTicker, setMetricsTicker] = useState<string>('NVDA');
  const [metricsName, setMetricsName] = useState<string>('revenue');
  const [metricsRows, setMetricsRows] = useState<MetricRow[]>([]);
  const [metricsLoading, setMetricsLoading] = useState(false);

  // Filings & ingest state
  const [filings, setFilings] = useState<FilingItem[]>([]);
  const [selectedFilingId, setSelectedFilingId] = useState<number | null>(null);
  const [filingChunks, setFilingChunks] = useState<Array<{ id: number; chunk_index: number; section: string; content: string }>>([]);
  const [ingestForm, setIngestForm] = useState<DocumentIngestPayload>({
    ticker: 'NVDA',
    doc_type: 'RESEARCH_NOTE',
    fiscal_year: 2025,
    fiscal_quarter: 'Q4',
    title: 'NVDA Networking & NIM Software Attach Update',
    section: 'Analyst Note - Software Attach',
    content:
      'Channel checks indicate NVIDIA Spectrum-X Ethernet networking and NIM enterprise AI inference subscriptions are expanding gross margin durability as Blackwell NVL72 rack-scale systems move from initial yield ramp into volume production.',
  });
  const [ingestStatus, setIngestStatus] = useState<string | null>(null);
  const [ingesting, setIngesting] = useState(false);

  // History state
  const [history, setHistory] = useState<RunHistoryItem[]>([]);

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
    api.companies().then(setCompanies).catch(() => {});
  }, []);

  useEffect(() => {
    if (tab === 'metrics') {
      setMetricsLoading(true);
      api
        .metrics({ ticker: metricsTicker || undefined, metric_name: metricsName || undefined })
        .then(setMetricsRows)
        .finally(() => setMetricsLoading(false));
    } else if (tab === 'filings') {
      api.filings().then(setFilings).catch(() => {});
    } else if (tab === 'history') {
      api.history().then(setHistory).catch(() => {});
    }
  }, [tab, metricsTicker, metricsName]);

  const handleRunResearch = async (e?: React.FormEvent, overrideQuery?: string, overrideTicker?: string | null) => {
    if (e) e.preventDefault();
    const activeQuery = (overrideQuery ?? query).trim();
    const activeTicker = overrideTicker !== undefined ? overrideTicker : tickerFilter;
    if (!activeQuery || isRunning) return;

    setIsRunning(true);
    setError(null);
    setResult(null);
    setShowUnverified(false);
    setLiveTrace([]);
    setLiveIntent(undefined);
    setActiveNode('classify_intent');

    try {
      const finalRes = await api.streamResearch(activeQuery, activeTicker, (evt) => {
        if (evt.intent) {
          setLiveIntent(evt.intent);
        }
        if (evt.trace_step) {
          setLiveTrace((prev) => [...prev, evt.trace_step!]);
        }
        if (evt.node === 'classify_intent') {
          setActiveNode(evt.intent === 'qualitative_rag' ? 'hybrid_rag_search' : 'sql_pipeline');
        } else if (evt.node === 'sql_pipeline') {
          setActiveNode(evt.intent === 'hybrid' ? 'hybrid_rag_search' : 'synthesise');
        } else if (evt.node === 'hybrid_rag_search') {
          setActiveNode('synthesise');
        } else if (evt.node === 'synthesise') {
          setActiveNode('verify_grounding');
        }
      });
      setResult(finalRes);
      setLiveTrace(finalRes.trace);
      setLiveIntent(finalRes.intent);
      setActiveNode(null);
      api.health().then(setHealth).catch(() => {});
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Research request failed');
      setActiveNode(null);
    } finally {
      setIsRunning(false);
    }
  };

  const handleSelectFiling = async (filingId: number) => {
    setSelectedFilingId(filingId);
    const chunks = await api.filingChunks(filingId);
    setFilingChunks(chunks);
  };

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    setIngesting(true);
    setIngestStatus(null);
    try {
      const res = await api.ingestDocument(ingestForm);
      setIngestStatus(`Embedded ${res.chunks_created} chunk(s) into pgvector (${res.accession_number})`);
      const updated = await api.filings();
      setFilings(updated);
      api.health().then(setHealth).catch(() => {});
    } catch (err) {
      setIngestStatus(`Error: ${err instanceof Error ? err.message : 'Ingest failed'}`);
    } finally {
      setIngesting(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <Layers size={20} />
          </div>
          <div>
            <h1>FinGraph // Hybrid SQL + RAG Research Assistant</h1>
            <p>LangGraph Intent Routing · Neon pgvector + FTS RRF · Deterministic SQL/Python Math</p>
          </div>
        </div>
        <div className="status-pills">
          {health ? (
            <>
              <span className="pill pill-green">
                <Database size={13} /> Neon Postgres + pgvector
              </span>
              <span className="pill pill-blue">
                <Sparkles size={13} /> {health.primary_model} / {health.embedding_model}
              </span>
              <span className="pill">
                {health.metrics_count} SQL rows · {health.chunks_count} RAG chunks
              </span>
            </>
          ) : (
            <span className="pill pill-amber">Connecting to FastAPI backend...</span>
          )}
        </div>
      </header>

      <nav className="nav-tabs">
        <button className={`nav-tab ${tab === 'research' ? 'active' : ''}`} onClick={() => setTab('research')}>
          <Search size={15} /> Research Terminal
        </button>
        <button className={`nav-tab ${tab === 'metrics' ? 'active' : ''}`} onClick={() => setTab('metrics')}>
          <BarChart3 size={15} /> SQL Metrics Explorer
        </button>
        <button className={`nav-tab ${tab === 'filings' ? 'active' : ''}`} onClick={() => setTab('filings')}>
          <BookOpen size={15} /> Filings & Ingest
        </button>
        <button className={`nav-tab ${tab === 'history' ? 'active' : ''}`} onClick={() => setTab('history')}>
          <History size={15} /> Run History
        </button>
      </nav>

      {tab === 'research' && (
        <>
          <section className="query-box">
            <form className="query-form" onSubmit={handleRunResearch}>
              <input
                className="query-input"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Ask a multi-quarter financial math question, a qualitative 10-K/earnings question, or both..."
              />
              <button className="btn-primary" type="submit" disabled={isRunning || !query.trim()}>
                {isRunning ? <Loader2 size={16} className="spin" /> : <Play size={16} />}
                {isRunning ? 'Running Graph...' : 'Run Research'}
              </button>
            </form>

            <div className="filter-row">
              <div className="ticker-chips">
                <span style={{ fontSize: 12, color: 'var(--text-muted)', marginRight: 4 }}>Scope Ticker:</span>
                {[null, ...companies.map((c) => c.ticker)].map((t) => (
                  <button
                    key={t ?? 'ALL'}
                    type="button"
                    className={`chip ${tickerFilter === t ? 'active' : ''}`}
                    onClick={() => setTickerFilter(t)}
                  >
                    {t ?? 'ALL COVERAGE'}
                  </button>
                ))}
              </div>
              <span style={{ fontSize: 11.5, color: 'var(--text-dim)' }}>
                Arithmetic executed deterministically in SQL/Python — never by LLM estimation
              </span>
            </div>

            <div className="presets-grid">
              {SAMPLE_QUERIES.map((sample, idx) => (
                <button
                  key={idx}
                  type="button"
                  className="preset-btn"
                  onClick={() => {
                    setQuery(sample.query);
                    setTickerFilter(sample.ticker);
                    handleRunResearch(undefined, sample.query, sample.ticker);
                  }}
                >
                  <span className={`pill ${sample.color} preset-tag`} style={{ padding: '2px 7px' }}>
                    {sample.tag}
                  </span>
                  <span className="preset-text">{sample.query}</span>
                </button>
              ))}
            </div>
          </section>

          <LangGraphPipeline trace={liveTrace} activeNode={activeNode} isLoading={isRunning} intent={liveIntent} />

          {error && (
            <div className="card" style={{ borderColor: 'var(--rose)', marginBottom: 16 }}>
              <strong style={{ color: 'var(--rose)' }}>Pipeline Error:</strong> {error}
            </div>
          )}

          {result && (
            <div className="grid-2">
              <div>
                <div className="card">
                  <div className="section-title">
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                      <Activity size={16} color="var(--accent)" />
                      Grounded Research Synthesis
                    </span>
                    <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
                      <span className={intentBadgeClass(result.intent)}>{result.intent}</span>
                      {result.grounding_status === 'verified' ? (
                        <span className="pill pill-green">
                          <ShieldCheck size={13} /> VERIFIED
                        </span>
                      ) : (
                        <span className="pill pill-amber">
                          <ShieldAlert size={13} /> UNVERIFIED
                        </span>
                      )}
                      <span className="pill mono">{(result.latency_ms / 1000).toFixed(1)}s</span>
                    </div>
                  </div>

                  <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 12 }}>
                    <strong>Router Rationale:</strong> {result.route_reasoning}
                  </div>

                  {result.grounding_issues.length > 0 && (
                    <div
                      style={{
                        background: 'var(--amber-soft)',
                        border: '1px solid rgba(251, 191, 36, 0.35)',
                        borderRadius: 10,
                        padding: '10px 12px',
                        marginBottom: 14,
                        fontSize: 12.5,
                      }}
                    >
                      <strong style={{ color: 'var(--amber)' }}>Grounding Diagnostics:</strong>
                      <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                        {result.grounding_issues.map((iss, i) => (
                          <li key={i}>{iss}</li>
                        ))}
                      </ul>
                      {result.unverified_draft && (
                        <button
                          type="button"
                          className="btn-secondary"
                          style={{ marginTop: 8 }}
                          onClick={() => setShowUnverified((v) => !v)}
                        >
                          {showUnverified ? 'Hide Unverified Draft' : 'Inspect Rejected Draft'}
                        </button>
                      )}
                    </div>
                  )}

                  {showUnverified && result.unverified_draft && (
                    <pre className="code-block">{JSON.stringify(result.unverified_draft, null, 2)}</pre>
                  )}

                  <p className="summary-prose">{result.answer.summary}</p>

                  <h4 style={{ margin: '0 0 10px', fontSize: 13, color: 'var(--text-muted)' }}>
                    Evidence-Backed Claims ({result.answer.claims.length})
                  </h4>
                  {result.answer.claims.map((claim, idx) => (
                    <div key={idx} className="claim-card">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span className={intentBadgeClass(claim.evidence_type === 'sql' ? 'quantitative_sql' : claim.evidence_type === 'rag' ? 'qualitative_rag' : 'hybrid')}>
                          evidence: {claim.evidence_type}
                        </span>
                        <span className="mono" style={{ fontSize: 11, color: 'var(--text-dim)' }}>
                          Claim #{idx + 1}
                        </span>
                      </div>
                      <p className="claim-statement">{claim.statement}</p>
                      <div className="citations-list">
                        {claim.citations.map((cit, cIdx) => (
                          <span key={cIdx} className="citation-chip">
                            {cit}
                          </span>
                        ))}
                      </div>
                    </div>
                  ))}

                  {result.answer.limitations.length > 0 && (
                    <div style={{ marginTop: 14, fontSize: 12, color: 'var(--text-dim)' }}>
                      <strong>Scope & Limitations:</strong> {result.answer.limitations.join(' · ')}
                    </div>
                  )}

                  <div style={{ marginTop: 12, fontSize: 11, color: 'var(--text-dim)' }} className="mono">
                    Models: {result.model_used} · Run ID: #{result.run_id ?? '-'}
                  </div>
                </div>
              </div>

              <div>
                {(result.sql_query || result.computed_metrics.length > 0) && (
                  <div className="card">
                    <div className="section-title">
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                        <Terminal size={16} color="var(--emerald)" />
                        Deterministic SQL + Python Engine
                      </span>
                      <span className="pill pill-blue">{result.sql_results.length} rows</span>
                    </div>

                    {result.computed_metrics.length > 0 && (
                      <div className="computed-grid">
                        {result.computed_metrics.slice(0, 6).map((cm, idx) => (
                          <div key={idx} className="metric-tile">
                            <div className="metric-tile-label">{cm.label}</div>
                            <div className="metric-tile-val">
                              {cm.unit === 'USD_MILLIONS'
                                ? `$${cm.value.toLocaleString()}M`
                                : cm.unit === 'PERCENT'
                                ? `${cm.value}%`
                                : cm.unit === 'BPS'
                                ? `${cm.value > 0 ? '+' : ''}${cm.value} bps`
                                : cm.value.toLocaleString()}
                            </div>
                            <div className="metric-tile-formula">{cm.formula}</div>
                          </div>
                        ))}
                      </div>
                    )}

                    <MetricsChart rows={result.sql_results} />

                    {result.sql_query && <pre className="code-block">{result.sql_query}</pre>}

                    {result.sql_results.length > 0 && (
                      <div className="table-wrap" style={{ maxHeight: 260, overflowY: 'auto' }}>
                        <table>
                          <thead>
                            <tr>
                              {Object.keys(result.sql_results[0]).map((col) => (
                                <th key={col}>{col}</th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {result.sql_results.slice(0, 24).map((row, idx) => (
                              <tr key={idx}>
                                {Object.keys(result.sql_results[0]).map((col) => (
                                  <td key={col} className="mono">
                                    {String(row[col] ?? '')}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}

                {result.rag_results.length > 0 && (
                  <div className="card">
                    <div className="section-title">
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                        <BookOpen size={16} color="var(--purple)" />
                        Hybrid Search (pgvector + FTS RRF)
                      </span>
                      <span className="pill pill-purple">{result.rag_results.length} chunks</span>
                    </div>

                    {result.rag_results.map((chunk) => (
                      <div key={chunk.id} className="chunk-card">
                        <div className="chunk-meta">
                          <div style={{ display: 'flex', gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
                            <span className="pill pill-blue" style={{ padding: '2px 7px', fontSize: 11 }}>
                              {chunk.ticker}
                            </span>
                            <span className="pill" style={{ padding: '2px 7px', fontSize: 11 }}>
                              {chunk.doc_type} · FY{chunk.fiscal_year} {chunk.fiscal_quarter}
                            </span>
                            <strong style={{ fontSize: 12.5 }}>{chunk.section}</strong>
                          </div>
                          <div className="chunk-scores">
                            <span>RRF: {chunk.rrf_score.toFixed(4)}</span>
                            <span>Cos: {chunk.cosine_similarity.toFixed(3)}</span>
                            <span>FTS: {chunk.fts_rank ? `#${chunk.fts_rank}` : '-'}</span>
                          </div>
                        </div>
                        <p className="chunk-body">{chunk.content}</p>
                        <div className="mono" style={{ fontSize: 10.5, color: 'var(--text-dim)', marginTop: 6 }}>
                          Accession: {chunk.accession_number} · {chunk.title}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {tab === 'metrics' && (
        <div className="card">
          <div className="section-title">
            <span>Structured SQL Metrics Store (Neon PostgreSQL)</span>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <select
                value={metricsTicker}
                onChange={(e) => setMetricsTicker(e.target.value)}
                style={{ background: 'var(--bg)', color: 'var(--text)', border: '1px solid var(--border)', borderRadius: 8, padding: '6px 10px' }}
              >
                <option value="">All Tickers</option>
                {companies.map((c) => (
                  <option key={c.ticker} value={c.ticker}>
                    {c.ticker} — {c.name}
                  </option>
                ))}
              </select>
              <select
                value={metricsName}
                onChange={(e) => setMetricsName(e.target.value)}
                style={{ background: 'var(--bg)', color: 'var(--text)', border: '1px solid var(--border)', borderRadius: 8, padding: '6px 10px' }}
              >
                <option value="">All Metrics</option>
                {[
                  'revenue',
                  'gross_profit',
                  'operating_income',
                  'net_income',
                  'free_cash_flow',
                  'capex',
                  'rd_expense',
                  'gross_margin_pct',
                  'operating_margin_pct',
                  'eps_diluted',
                ].map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <MetricsChart rows={metricsRows as unknown as Record<string, unknown>[]} />

          {metricsLoading ? (
            <p className="muted">Loading financial metrics...</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Ticker</th>
                    <th>Period</th>
                    <th>Period End</th>
                    <th>Metric</th>
                    <th>Value</th>
                    <th>Unit</th>
                    <th>Filing</th>
                    <th>Accession</th>
                  </tr>
                </thead>
                <tbody>
                  {metricsRows.map((m, i) => (
                    <tr key={i}>
                      <td className="mono">{m.ticker}</td>
                      <td className="mono">
                        FY{m.fiscal_year} {m.fiscal_quarter}
                      </td>
                      <td className="mono">{m.period_end}</td>
                      <td className="mono">{m.metric_name}</td>
                      <td className="mono" style={{ color: 'var(--emerald)' }}>
                        {m.value.toLocaleString()}
                      </td>
                      <td className="mono muted">{m.unit}</td>
                      <td>{m.source_filing}</td>
                      <td className="mono muted">{m.accession_number}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {tab === 'filings' && (
        <div className="grid-2">
          <div className="card">
            <div className="section-title">
              <span>Ingested Filings & Earnings Transcripts ({filings.length})</span>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Ticker</th>
                    <th>Type</th>
                    <th>Period</th>
                    <th>Title</th>
                    <th>Chunks</th>
                  </tr>
                </thead>
                <tbody>
                  {filings.map((f) => (
                    <tr
                      key={f.id}
                      onClick={() => handleSelectFiling(f.id)}
                      style={{
                        cursor: 'pointer',
                        background: selectedFilingId === f.id ? 'var(--accent-soft)' : undefined,
                      }}
                    >
                      <td className="mono">{f.ticker}</td>
                      <td>{f.doc_type}</td>
                      <td className="mono">
                        FY{f.fiscal_year} {f.fiscal_quarter}
                      </td>
                      <td>{f.title}</td>
                      <td className="mono">{f.chunk_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {filingChunks.length > 0 && (
              <div style={{ marginTop: 16 }}>
                <h4 style={{ margin: '0 0 8px', fontSize: 13 }}>Stored Vector & FTS Chunks</h4>
                {filingChunks.map((c) => (
                  <div key={c.id} className="chunk-card">
                    <div className="chunk-meta">
                      <strong>{c.section}</strong>
                      <span className="mono" style={{ fontSize: 11, color: 'var(--text-dim)' }}>
                        chunk #{c.chunk_index}
                      </span>
                    </div>
                    <p className="chunk-body">{c.content}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="section-title">
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
                <FilePlus2 size={16} color="var(--accent)" />
                Ingest New Filing / Analyst Note
              </span>
            </div>
            <form onSubmit={handleIngest}>
              <div className="form-grid">
                <div className="field">
                  <label>Ticker</label>
                  <input
                    value={ingestForm.ticker}
                    onChange={(e) => setIngestForm({ ...ingestForm, ticker: e.target.value.toUpperCase() })}
                    required
                  />
                </div>
                <div className="field">
                  <label>Document Type</label>
                  <select
                    value={ingestForm.doc_type}
                    onChange={(e) =>
                      setIngestForm({
                        ...ingestForm,
                        doc_type: e.target.value as DocumentIngestPayload['doc_type'],
                      })
                    }
                  >
                    <option value="RESEARCH_NOTE">RESEARCH_NOTE</option>
                    <option value="10-K">10-K</option>
                    <option value="10-Q">10-Q</option>
                    <option value="EARNINGS_CALL">EARNINGS_CALL</option>
                  </select>
                </div>
                <div className="field">
                  <label>Fiscal Year</label>
                  <input
                    type="number"
                    value={ingestForm.fiscal_year}
                    onChange={(e) => setIngestForm({ ...ingestForm, fiscal_year: Number(e.target.value) })}
                    required
                  />
                </div>
                <div className="field">
                  <label>Fiscal Quarter</label>
                  <select
                    value={ingestForm.fiscal_quarter}
                    onChange={(e) =>
                      setIngestForm({
                        ...ingestForm,
                        fiscal_quarter: e.target.value as DocumentIngestPayload['fiscal_quarter'],
                      })
                    }
                  >
                    <option value="Q1">Q1</option>
                    <option value="Q2">Q2</option>
                    <option value="Q3">Q3</option>
                    <option value="Q4">Q4</option>
                    <option value="FY">FY</option>
                  </select>
                </div>
              </div>
              <div className="field" style={{ marginBottom: 12 }}>
                <label>Title</label>
                <input
                  value={ingestForm.title}
                  onChange={(e) => setIngestForm({ ...ingestForm, title: e.target.value })}
                  required
                />
              </div>
              <div className="field" style={{ marginBottom: 12 }}>
                <label>Section</label>
                <input
                  value={ingestForm.section}
                  onChange={(e) => setIngestForm({ ...ingestForm, section: e.target.value })}
                  required
                />
              </div>
              <div className="field" style={{ marginBottom: 14 }}>
                <label>Passage Content (auto-chunked & embedded via Gemini Embedding 2)</label>
                <textarea
                  value={ingestForm.content}
                  onChange={(e) => setIngestForm({ ...ingestForm, content: e.target.value })}
                  required
                />
              </div>
              <button className="btn-primary" style={{ height: 40 }} type="submit" disabled={ingesting}>
                {ingesting ? <Loader2 size={15} className="spin" /> : <CheckCircle2 size={15} />}
                {ingesting ? 'Embedding & Storing...' : 'Embed & Store in pgvector'}
              </button>
              {ingestStatus && (
                <p style={{ marginTop: 10, fontSize: 12.5, color: ingestStatus.startsWith('Error') ? 'var(--rose)' : 'var(--emerald)' }}>
                  {ingestStatus}
                </p>
              )}
            </form>
          </div>
        </div>
      )}

      {tab === 'history' && (
        <div className="card">
          <div className="section-title">
            <span>Research Audit Log ({history.length})</span>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Query</th>
                  <th>Route</th>
                  <th>Grounding</th>
                  <th>SQL Rows</th>
                  <th>RAG Chunks</th>
                  <th>Models</th>
                  <th>Latency</th>
                </tr>
              </thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="mono">#{h.id}</td>
                    <td style={{ maxWidth: 420 }}>{h.query}</td>
                    <td>
                      <span className={intentBadgeClass(h.intent)}>{h.intent}</span>
                    </td>
                    <td>
                      <span className={h.grounding_status === 'verified' ? 'pill pill-green' : 'pill pill-amber'}>
                        {h.grounding_status}
                      </span>
                    </td>
                    <td className="mono">{h.sql_rows_count}</td>
                    <td className="mono">{h.rag_chunks_count}</td>
                    <td className="mono" style={{ fontSize: 11 }}>
                      {h.model_used}
                    </td>
                    <td className="mono">{(h.latency_ms / 1000).toFixed(1)}s</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
