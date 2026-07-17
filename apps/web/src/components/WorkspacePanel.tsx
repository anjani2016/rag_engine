"use client";

import { useMemo, useState } from "react";
import {
  type AnalysisResponse,
  type AnalyzeMode,
  type PeerDocument,
  type ProjectInfo,
  type QueryResponse,
  type UserDocType,
  analyzeProject,
  listPeerDocuments,
  queryRag,
} from "@/lib/api";
import { AppError } from "@/lib/errors";

type Props = {
  project: string;
  projectInfo: ProjectInfo | null;
};

type Mode = "ask" | "analyze";

const SAMPLE_QUESTIONS = [
  "What liquidated damages and bid bond are in the ITB?",
  "How does the ACME quotation deviate from the ITB schedule?",
  "Which ASTM pipe grades are required in MR-PIP-210?",
];

const FOCUS_REVIEW =
  "Track compliance and risks against client specs / master plan in admin/. Highlight concerns, positives, negatives, and actions.";
const FOCUS_COMPARE =
  "Compare these two documents against the admin baseline. Track progress/slippage and highlight issues and actions.";

/**
 * Project-scoped Q&A and user-directed analysis / comparison.
 */
export function WorkspacePanel({ project, projectInfo }: Props) {
  const [mode, setMode] = useState<Mode>("ask");
  const [analyzeMode, setAnalyzeMode] = useState<AnalyzeMode>("review_against_admin");
  const [subjectDocType, setSubjectDocType] = useState<UserDocType>("reports");
  const [subjectSource, setSubjectSource] = useState("");
  const [docAKey, setDocAKey] = useState("");
  const [docBKey, setDocBKey] = useState("");
  const [question, setQuestion] = useState(SAMPLE_QUESTIONS[1]);
  const [focus, setFocus] = useState(FOCUS_REVIEW);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<QueryResponse | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResponse | null>(null);

  const peerDocs = useMemo(() => listPeerDocuments(projectInfo), [projectInfo]);
  const subjectSources = useMemo(() => {
    return (
      projectInfo?.doc_types.find((item) => item.doc_type === subjectDocType)?.sources ?? []
    );
  }, [projectInfo, subjectDocType]);

  function parsePeerKey(key: string): PeerDocument | null {
    return peerDocs.find((item) => item.key === key) ?? null;
  }

  async function onAsk() {
    if (!project) return;
    setBusy(true);
    setError(null);
    setAnalysis(null);
    try {
      setAnswer(await queryRag(project, question));
    } catch (err) {
      setAnswer(null);
      setError(err instanceof AppError ? err.message : "Query failed");
    } finally {
      setBusy(false);
    }
  }

  async function onAnalyze() {
    if (!project) return;
    setBusy(true);
    setError(null);
    setAnswer(null);
    try {
      if (analyzeMode === "compare_documents") {
        const docA = parsePeerKey(docAKey);
        const docB = parsePeerKey(docBKey);
        if (!docA || !docB) {
          throw new AppError("Select two different peer documents to compare");
        }
        setAnalysis(
          await analyzeProject(project, {
            mode: "compare_documents",
            focus,
            docTypeA: docA.docType,
            sourceA: docA.source,
            docTypeB: docB.docType,
            sourceB: docB.source,
          }),
        );
      } else {
        setAnalysis(
          await analyzeProject(project, {
            mode: "review_against_admin",
            subjectDocType,
            subjectSource: subjectSource || undefined,
            focus,
          }),
        );
      }
    } catch (err) {
      setAnalysis(null);
      setError(err instanceof AppError ? err.message : "Analysis failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel chat">
      <h2>Workspace</h2>
      {!project ? (
        <p className="muted">Select or seed a project to begin.</p>
      ) : (
        <>
          <p className="muted">
            Active project: <strong>{project}</strong> · baseline always{" "}
            <code>admin/</code>
          </p>

          <div className="btn-row">
            <button
              type="button"
              className={mode === "ask" ? undefined : "secondary"}
              disabled={busy}
              onClick={() => setMode("ask")}
            >
              Ask
            </button>
            <button
              type="button"
              className={mode === "analyze" ? undefined : "secondary"}
              disabled={busy}
              onClick={() => setMode("analyze")}
            >
              Analyze / compare
            </button>
          </div>

          {mode === "ask" ? (
            <>
              <label>
                Question
                <textarea
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  disabled={busy}
                />
              </label>
              <div className="btn-row">
                <button
                  type="button"
                  disabled={busy || question.trim().length < 3}
                  onClick={() => void onAsk()}
                >
                  {busy ? "Retrieving…" : "Ask project"}
                </button>
                {SAMPLE_QUESTIONS.map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    className="secondary"
                    disabled={busy}
                    onClick={() => setQuestion(sample)}
                  >
                    {sample.slice(0, 26)}…
                  </button>
                ))}
              </div>
            </>
          ) : (
            <>
              <label>
                Mode
                <select
                  value={analyzeMode}
                  onChange={(event) => {
                    const next = event.target.value as AnalyzeMode;
                    setAnalyzeMode(next);
                    setFocus(next === "compare_documents" ? FOCUS_COMPARE : FOCUS_REVIEW);
                  }}
                  disabled={busy}
                >
                  <option value="review_against_admin">
                    Analyze against admin (default)
                  </option>
                  <option value="compare_documents">
                    Compare any two peer documents
                  </option>
                </select>
              </label>

              {analyzeMode === "review_against_admin" ? (
                <>
                  <label>
                    Document type to analyze
                    <select
                      value={subjectDocType}
                      onChange={(event) => {
                        setSubjectDocType(event.target.value as UserDocType);
                        setSubjectSource("");
                      }}
                      disabled={busy}
                    >
                      <option value="quotations">quotations</option>
                      <option value="datasheets">datasheets</option>
                      <option value="reports">reports</option>
                    </select>
                  </label>
                  <label>
                    Specific file (optional)
                    <select
                      value={subjectSource}
                      onChange={(event) => setSubjectSource(event.target.value)}
                      disabled={busy}
                    >
                      <option value="">All files in {subjectDocType}/</option>
                      {subjectSources.map((source) => (
                        <option key={source} value={source}>
                          {source}
                        </option>
                      ))}
                    </select>
                  </label>
                </>
              ) : (
                <>
                  <label>
                    Document A
                    <select
                      value={docAKey}
                      onChange={(event) => setDocAKey(event.target.value)}
                      disabled={busy || peerDocs.length < 2}
                    >
                      <option value="">Select peer document…</option>
                      {peerDocs.map((doc) => (
                        <option key={doc.key} value={doc.key}>
                          {doc.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    Document B
                    <select
                      value={docBKey}
                      onChange={(event) => setDocBKey(event.target.value)}
                      disabled={busy || peerDocs.length < 2}
                    >
                      <option value="">Select peer document…</option>
                      {peerDocs.map((doc) => (
                        <option key={doc.key} value={doc.key}>
                          {doc.label}
                        </option>
                      ))}
                    </select>
                  </label>
                  {peerDocs.length < 2 ? (
                    <p className="muted">
                      Need at least two indexed peer docs (quotations / datasheets / reports).
                    </p>
                  ) : null}
                </>
              )}

              <label>
                What should be compared or analyzed?
                <textarea
                  value={focus}
                  onChange={(event) => setFocus(event.target.value)}
                  disabled={busy}
                  placeholder="e.g. Track vendor progress report against master planning schedule; highlight slips > 7 days."
                />
              </label>

              <button
                type="button"
                disabled={
                  busy ||
                  (analyzeMode === "compare_documents" &&
                    (!docAKey || !docBKey || docAKey === docBKey))
                }
                onClick={() => void onAnalyze()}
              >
                {busy ? "Analyzing…" : "Run analysis"}
              </button>
              <p className="muted">
                Baseline is always <code>admin/</code>. Peer docs are reviewed or compared using
                your focus text (progress tracking, commercial gaps, etc.).
              </p>
            </>
          )}

          {error ? <div className="error">{error}</div> : null}

          {answer ? (
            <div className="stack">
              <div>
                <p className="muted" style={{ marginBottom: "0.4rem" }}>
                  Answer · {answer.model}
                </p>
                <div className="answer">{answer.answer}</div>
              </div>
              <CitationList citations={answer.citations} />
            </div>
          ) : null}

          {analysis ? (
            <div className="stack">
              <div>
                <p className="muted" style={{ marginBottom: "0.4rem" }}>
                  {analysis.mode} · baseline={analysis.baseline}
                  {analysis.subject_source
                    ? ` · subject=${analysis.subject_doc_type}/${analysis.subject_source}`
                    : analysis.subject_doc_type
                      ? ` · subject=${analysis.subject_doc_type}`
                      : ""}
                  {analysis.document_a && analysis.document_b
                    ? ` · ${analysis.document_a} vs ${analysis.document_b}`
                    : ""}{" "}
                  · {analysis.model}
                </p>
                {analysis.focus ? (
                  <p className="muted" style={{ marginTop: 0 }}>
                    Focus: {analysis.focus}
                  </p>
                ) : null}
                <div className="answer">{analysis.summary}</div>
              </div>
              <FindingBlock title="Concerns" items={analysis.concerns} tone="warn" />
              <FindingBlock title="Positives" items={analysis.positives} tone="ok" />
              <FindingBlock title="Negatives" items={analysis.negatives} tone="bad" />
              <FindingBlock title="Action points" items={analysis.action_points} tone="accent" />
              <CitationList citations={analysis.citations} />
            </div>
          ) : null}
        </>
      )}
    </section>
  );
}

function FindingBlock({
  title,
  items,
  tone,
}: {
  title: string;
  items: string[];
  tone: "warn" | "ok" | "bad" | "accent";
}) {
  return (
    <div className={`finding ${tone}`}>
      <h3>{title}</h3>
      {items.length ? (
        <ul>
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="muted">None identified in retrieved context.</p>
      )}
    </div>
  );
}

function CitationList({
  citations,
}: {
  citations: {
    source: string;
    doc_type: string;
    page: number | null;
    score: number | null;
    excerpt: string;
    role?: string | null;
  }[];
}) {
  return (
    <div>
      <p className="muted" style={{ marginBottom: "0.5rem" }}>
        Citations
      </p>
      <div className="citations">
        {citations.length ? (
          citations.map((citation, index) => (
            <article className="citation" key={`${citation.source}-${index}`}>
              <header>
                <span>{citation.source}</span>
                <span>{citation.doc_type}</span>
                {citation.role ? <span>{citation.role}</span> : null}
                {citation.page != null ? <span>page {citation.page}</span> : null}
                {citation.score != null ? <span>score {citation.score.toFixed(3)}</span> : null}
              </header>
              <p>{citation.excerpt}</p>
            </article>
          ))
        ) : (
          <p className="muted">No passages retrieved.</p>
        )}
      </div>
    </div>
  );
}
