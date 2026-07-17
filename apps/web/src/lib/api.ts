import { ApiError } from "./errors";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export type DocType = "admin" | "quotations" | "datasheets" | "reports";
export type UserDocType = "quotations" | "datasheets" | "reports";
export type AnalyzeMode = "review_against_admin" | "compare_documents";

export type HealthResponse = {
  status: string;
  chat_model: string;
  embed_model: string;
  ollama_reachable: boolean;
  chroma_path: string;
  indexed_chunks: number;
};

export type Citation = {
  source: string;
  project: string;
  doc_type: string;
  page: number | null;
  score: number | null;
  excerpt: string;
  role?: string | null;
};

export type DocTypeStats = {
  doc_type: string;
  chunk_count: number;
  sources: string[];
};

export type ProjectInfo = {
  name: string;
  path: string;
  indexed_chunks: number;
  sources: string[];
  doc_types: DocTypeStats[];
  on_disk: boolean;
};

export type ProjectsResponse = {
  projects: ProjectInfo[];
  total_chunks: number;
};

export type QueryResponse = {
  answer: string;
  citations: Citation[];
  model: string;
  project: string;
};

export type AnalysisResponse = {
  project: string;
  mode: AnalyzeMode;
  baseline: string;
  subject_doc_type: UserDocType | null;
  subject_source: string | null;
  document_a: string | null;
  document_b: string | null;
  focus: string;
  summary: string;
  concerns: string[];
  positives: string[];
  negatives: string[];
  action_points: string[];
  citations: Citation[];
  model: string;
};

export type IngestResponse = {
  files_processed: number;
  chunks_indexed: number;
  project: string;
  doc_type: string | null;
  sources: string[];
};

export type PeerDocument = {
  key: string;
  docType: UserDocType;
  source: string;
  label: string;
};

/** Flatten indexed peer documents for UI pickers. */
export function listPeerDocuments(projectInfo: ProjectInfo | null): PeerDocument[] {
  if (!projectInfo) return [];
  const peers: PeerDocument[] = [];
  for (const stats of projectInfo.doc_types) {
    if (stats.doc_type === "admin") continue;
    if (!["quotations", "datasheets", "reports"].includes(stats.doc_type)) continue;
    for (const source of stats.sources) {
      const docType = stats.doc_type as UserDocType;
      peers.push({
        key: `${docType}::${source}`,
        docType,
        source,
        label: `${docType}/${source}`,
      });
    }
  }
  return peers.sort((a, b) => a.label.localeCompare(b.label));
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the RAG API. Is FastAPI running on :8000?", 0);
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const payload = (await response.json()) as { detail?: string | { msg?: string }[] };
      if (typeof payload.detail === "string") detail = payload.detail;
      else if (Array.isArray(payload.detail)) {
        detail = payload.detail.map((item) => item.msg ?? JSON.stringify(item)).join("; ");
      }
    } catch {
      // keep statusText
    }
    throw new ApiError(detail, response.status);
  }

  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/health");
}

export function fetchProjects(): Promise<ProjectsResponse> {
  return request<ProjectsResponse>("/api/projects");
}

export function createProject(name: string): Promise<ProjectInfo> {
  return request<ProjectInfo>("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
}

export function queryRag(
  project: string,
  question: string,
  docType?: DocType | null,
): Promise<QueryResponse> {
  return request<QueryResponse>("/api/query", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project,
      question,
      doc_type: docType ?? null,
    }),
  });
}

export type AnalyzeOptions = {
  mode?: AnalyzeMode;
  subjectDocType?: UserDocType;
  subjectSource?: string;
  focus?: string;
  docTypeA?: UserDocType;
  sourceA?: string;
  docTypeB?: UserDocType;
  sourceB?: string;
};

export function analyzeProject(
  project: string,
  options: AnalyzeOptions = {},
): Promise<AnalysisResponse> {
  return request<AnalysisResponse>("/api/analyze", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      project,
      mode: options.mode ?? "review_against_admin",
      subject_doc_type: options.subjectDocType ?? "quotations",
      subject_source: options.subjectSource ?? null,
      focus: options.focus ?? "",
      doc_type_a: options.docTypeA ?? null,
      source_a: options.sourceA ?? null,
      doc_type_b: options.docTypeB ?? null,
      source_b: options.sourceB ?? null,
    }),
  });
}

export function seedCorpus(): Promise<IngestResponse> {
  return request<IngestResponse>("/api/ingest/seed", { method: "POST" });
}

export function ingestProject(project: string): Promise<IngestResponse> {
  const body = new FormData();
  body.append("project", project);
  return request<IngestResponse>("/api/ingest/project", { method: "POST", body });
}

export function uploadDocument(
  file: File,
  project: string,
  docType: UserDocType,
): Promise<IngestResponse> {
  const body = new FormData();
  body.append("project", project);
  body.append("doc_type", docType);
  body.append("file", file);
  return request<IngestResponse>("/api/ingest/upload", { method: "POST", body });
}
