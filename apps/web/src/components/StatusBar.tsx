"use client";

import type { HealthResponse } from "@/lib/api";

type Props = {
  health: HealthResponse | null;
  loading: boolean;
};

/**
 * Compact health indicators for Ollama and the index.
 */
export function StatusBar({ health, loading }: Props) {
  if (loading && !health) {
    return <div className="muted">Checking API health…</div>;
  }

  if (!health) {
    return (
      <div className="status-row">
        <span className="pill">
          <span className="dot bad" />
          API offline
        </span>
      </div>
    );
  }

  return (
    <div className="status-row">
      <span className="pill">
        <span className={`dot ${health.ollama_reachable ? "ok" : "bad"}`} />
        Ollama <strong>{health.ollama_reachable ? "up" : "down"}</strong>
      </span>
      <span className="pill">
        Chat <strong>{health.chat_model}</strong>
      </span>
      <span className="pill">
        Embed <strong>{health.embed_model}</strong>
      </span>
      <span className="pill">
        Chunks <strong>{health.indexed_chunks}</strong>
      </span>
    </div>
  );
}
