"use client";

import { useState } from "react";
import {
  type IngestResponse,
  type ProjectInfo,
  type UserDocType,
  createProject,
  ingestProject,
  seedCorpus,
  uploadDocument,
} from "@/lib/api";
import { AppError } from "@/lib/errors";

type Props = {
  projects: ProjectInfo[];
  selected: string;
  onSelect: (name: string) => void;
  onChanged: () => Promise<void>;
};

/**
 * Project picker, admin ingest, and user document uploads.
 */
export function ProjectPanel({ projects, selected, onSelect, onChanged }: Props) {
  const [newName, setNewName] = useState("");
  const [docType, setDocType] = useState<UserDocType>("quotations");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const current = projects.find((item) => item.name === selected) ?? null;

  async function run(action: () => Promise<IngestResponse | ProjectInfo | void>) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = await action();
      if (result && "chunks_indexed" in result) {
        setMessage(
          `Indexed ${result.chunks_indexed} chunks from ${result.files_processed} file(s) in ${result.project}`,
        );
      } else if (result && "name" in result) {
        setMessage(`Created project ${result.name}`);
        onSelect(result.name);
      }
      await onChanged();
    } catch (err) {
      setError(err instanceof AppError ? err.message : "Request failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel stack">
      <h2>Projects</h2>
      <p className="muted">
        Admin drops baseline files into <code>data/raw/projects/&lt;project&gt;/admin/</code>. Users
        select a project, upload quotations / datasheets / reports, then ask or analyze.
      </p>

      <label>
        Active project
        <select
          value={selected}
          onChange={(event) => onSelect(event.target.value)}
          disabled={busy || projects.length === 0}
        >
          {projects.length === 0 ? <option value="">No projects yet</option> : null}
          {projects.map((project) => (
            <option key={project.name} value={project.name}>
              {project.name} ({project.indexed_chunks} chunks)
            </option>
          ))}
        </select>
      </label>

      <div className="btn-row">
        <button type="button" disabled={busy} onClick={() => void run(() => seedCorpus())}>
          Seed sample project
        </button>
        <button
          type="button"
          className="secondary"
          disabled={busy || !selected}
          onClick={() => void run(() => ingestProject(selected))}
        >
          Ingest project folder
        </button>
      </div>

      <label>
        New project (admin)
        <input
          type="text"
          value={newName}
          placeholder="e.g. north-refinery-turnaround"
          disabled={busy}
          onChange={(event) => setNewName(event.target.value)}
        />
      </label>
      <button
        type="button"
        className="secondary"
        disabled={busy || newName.trim().length < 2}
        onClick={() => void run(() => createProject(newName.trim()))}
      >
        Create project folders
      </button>

      <hr className="divider" />

      <h2>Add documents</h2>
      <label>
        Document type
        <select
          value={docType}
          onChange={(event) => setDocType(event.target.value as UserDocType)}
          disabled={busy || !selected}
        >
          <option value="quotations">Vendor quotations</option>
          <option value="datasheets">Data sheets</option>
          <option value="reports">Reports</option>
        </select>
      </label>

      <label>
        Upload PDF / MD / TXT / DOCX
        <input
          type="file"
          accept=".pdf,.md,.txt,.docx"
          disabled={busy || !selected}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (!file || !selected) return;
            void run(() => uploadDocument(file, selected, docType));
            event.target.value = "";
          }}
        />
      </label>

      {message ? <div className="success">{message}</div> : null}
      {error ? <div className="error">{error}</div> : null}

      {current ? (
        <div>
          <p className="muted" style={{ marginBottom: "0.4rem" }}>
            Indexed in <strong>{current.name}</strong>
          </p>
          {current.doc_types.length ? (
            current.doc_types.map((item) => (
              <div key={item.doc_type} style={{ marginBottom: "0.7rem" }}>
                <strong>
                  {item.doc_type} · {item.chunk_count}
                </strong>
                <ul className="source-list">
                  {item.sources.map((source) => (
                    <li key={source}>{source}</li>
                  ))}
                </ul>
              </div>
            ))
          ) : (
            <p className="muted">Nothing indexed yet for this project.</p>
          )}
        </div>
      ) : null}
    </section>
  );
}
