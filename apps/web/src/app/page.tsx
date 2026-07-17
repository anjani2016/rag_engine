"use client";

import { useCallback, useEffect, useState } from "react";
import { ProjectPanel } from "@/components/ProjectPanel";
import { StatusBar } from "@/components/StatusBar";
import { WorkspacePanel } from "@/components/WorkspacePanel";
import {
  type HealthResponse,
  type ProjectInfo,
  fetchHealth,
  fetchProjects,
} from "@/lib/api";

/**
 * Showcase home: project selection, uploads, Q&A, and analysis.
 */
export default function HomePage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [projects, setProjects] = useState<ProjectInfo[]>([]);
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const [nextHealth, nextProjects] = await Promise.all([fetchHealth(), fetchProjects()]);
      setHealth(nextHealth);
      setProjects(nextProjects.projects);
      setSelected((current) => {
        if (current && nextProjects.projects.some((item) => item.name === current)) {
          return current;
        }
        return nextProjects.projects[0]?.name ?? "";
      });
    } catch {
      setHealth(null);
      setProjects([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const id = window.setInterval(() => {
      void refresh();
    }, 20000);
    return () => window.clearInterval(id);
  }, [refresh]);

  return (
    <main className="app-shell">
      <header className="hero">
        <p className="muted" style={{ margin: 0, letterSpacing: "0.08em", textTransform: "uppercase" }}>
          Project workspace · local RAG pilot
        </p>
        <h1 className="brand">rag_engine</h1>
        <p className="tagline">
          Select a project, ask against its bid package, and analyze vendor quotations, datasheets,
          and reports for concerns, positives, negatives, and action points.
        </p>
        <StatusBar health={health} loading={loading} />
      </header>

      <div className="layout">
        <ProjectPanel
          projects={projects}
          selected={selected}
          onSelect={setSelected}
          onChanged={refresh}
        />
        <WorkspacePanel
          project={selected}
          projectInfo={projects.find((item) => item.name === selected) ?? null}
        />
      </div>
    </main>
  );
}
