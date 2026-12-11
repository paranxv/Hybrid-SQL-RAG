import React from 'react';
import { CheckCircle2, AlertTriangle, Loader2, GitBranch } from 'lucide-react';
import type { IntentType, TraceStep } from '../types';

interface Props {
  trace: TraceStep[];
  activeNode: string | null;
  isLoading: boolean;
  intent?: IntentType;
}

export const LangGraphPipeline: React.FC<Props> = ({ trace, activeNode, isLoading, intent }) => {
  if (!isLoading && trace.length === 0) return null;

  const expectedNodes =
    intent === 'qualitative_rag'
      ? ['classify_intent', 'hybrid_rag_search', 'synthesise', 'verify_grounding']
      : intent === 'quantitative_sql'
      ? ['classify_intent', 'sql_pipeline', 'synthesise', 'verify_grounding']
      : ['classify_intent', 'sql_pipeline', 'hybrid_rag_search', 'synthesise', 'verify_grounding'];

  const traceByNode = new Map<string, TraceStep>();
  for (const step of trace) {
    traceByNode.set(step.node, step);
  }

  return (
    <div style={{ marginBottom: 18 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8, fontSize: 12, color: 'var(--text-muted)' }}>
        <GitBranch size={14} color="var(--accent)" />
        <span>LangGraph Execution Trace</span>
        {intent && (
          <span className="pill pill-blue" style={{ padding: '2px 8px', fontSize: 11 }}>
            route: {intent}
          </span>
        )}
      </div>
      <div className="pipeline-strip">
        {expectedNodes.map((nodeName) => {
          const step = traceByNode.get(nodeName);
          const isRunning = isLoading && activeNode === nodeName && !step;
          const statusClass = step
            ? step.status === 'failed'
              ? 'failed'
              : 'completed'
            : isRunning
            ? 'running'
            : '';

          return (
            <div key={nodeName} className={`node-box ${statusClass}`}>
              <div className="node-head">
                <span>{nodeName}</span>
                {step ? (
                  step.status === 'failed' ? (
                    <AlertTriangle size={14} color="var(--rose)" />
                  ) : (
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--emerald)' }}>
                      <CheckCircle2 size={14} />
                      {step.duration_ms}ms
                    </span>
                  )
                ) : isRunning ? (
                  <Loader2 size={14} className="spin" color="var(--accent)" />
                ) : (
                  <span style={{ color: 'var(--text-dim)' }}>pending</span>
                )}
              </div>
              <div className="node-summary">
                {step ? step.summary : isRunning ? 'Executing node...' : 'Waiting for upstream route'}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
