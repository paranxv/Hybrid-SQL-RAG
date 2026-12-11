import React from 'react';

interface Props {
  rows: Record<string, unknown>[];
}

const TICKER_COLORS: Record<string, string> = {
  AAPL: '#38bdf8',
  MSFT: '#a78bfa',
  NVDA: '#34d399',
};

export const MetricsChart: React.FC<Props> = ({ rows }) => {
  // Render a clean grouped quarterly bar chart if SQL rows contain ticker + period + numeric value
  const parsed = rows
    .filter(
      (r) =>
        typeof r.ticker === 'string' &&
        (typeof r.value === 'number' || typeof r.total === 'number' || typeof r.revenue === 'number')
    )
    .map((r) => {
      const label =
        r.fiscal_year && r.fiscal_quarter
          ? `${String(r.fiscal_year).slice(-2)}${r.fiscal_quarter}`
          : r.fiscal_year
          ? `FY${r.fiscal_year}`
          : String(r.ticker);
      const val = Number(r.value ?? r.total ?? r.revenue ?? 0);
      return {
        ticker: String(r.ticker),
        metric: String(r.metric_name ?? 'value'),
        label,
        val,
        unit: String(r.unit ?? ''),
      };
    });

  if (parsed.length < 2) return null;

  const firstMetric = parsed[0].metric;
  const chartRows = parsed.filter((r) => r.metric === firstMetric).slice(0, 16);
  if (chartRows.length < 2) return null;

  const maxVal = Math.max(...chartRows.map((d) => Math.abs(d.val)), 1);

  return (
    <div style={{ marginBottom: 14, background: 'var(--bg-elevated)', border: '1px solid var(--border)', borderRadius: 10, padding: '12px 14px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
        <span style={{ fontSize: 12, fontWeight: 700 }}>
          SQL Series Visualization: <span className="mono" style={{ color: 'var(--accent)' }}>{firstMetric}</span>
        </span>
        <span className="mono" style={{ fontSize: 11, color: 'var(--text-dim)' }}>{chartRows[0].unit}</span>
      </div>
      <div style={{ display: 'flex', alignItems: 'flex-end', gap: 6, height: 120, paddingTop: 14 }}>
        {chartRows.map((d, idx) => {
          const pct = Math.max(6, Math.round((Math.abs(d.val) / maxVal) * 100));
          const color = TICKER_COLORS[d.ticker] || '#38bdf8';
          return (
            <div
              key={`${d.ticker}-${d.label}-${idx}`}
              style={{
                flex: 1,
                minWidth: 22,
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                height: '100%',
                justifyContent: 'flex-end',
              }}
              title={`${d.ticker} ${d.label}: ${d.val.toLocaleString()}`}
            >
              <span className="mono" style={{ fontSize: 9.5, color: 'var(--text-muted)', marginBottom: 4 }}>
                {d.val >= 1000 ? `${(d.val / 1000).toFixed(1)}k` : d.val}
              </span>
              <div
                style={{
                  width: '100%',
                  maxWidth: 34,
                  height: `${pct}%`,
                  background: `linear-gradient(180deg, ${color}, ${color}88)`,
                  borderRadius: '4px 4px 2px 2px',
                }}
              />
              <span className="mono" style={{ fontSize: 9.5, color: 'var(--text-dim)', marginTop: 5, whiteSpace: 'nowrap' }}>
                {d.ticker} {d.label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
};
