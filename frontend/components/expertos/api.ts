import type {
  AnalysisJob,
  AnalysisOutcome,
  ApprovalRecord,
  CaseResult,
  DraftVersion,
  Domain,
  ProcessingStatus,
  UploadResponse,
} from "./types";

/** Set NEXT_PUBLIC_EXPERTOS_API to the backend origin or its /api/v1 base URL. */
const CONFIGURED_API = process.env.NEXT_PUBLIC_EXPERTOS_API?.trim().replace(/\/+$/, "");
const API_BASE = CONFIGURED_API
  ? CONFIGURED_API.endsWith("/api/v1")
    ? CONFIGURED_API
    : `${CONFIGURED_API}/api/v1`
  : null;

export const isDemoMode = !API_BASE;

async function request<T>(
  path: string,
  token: string,
  options: RequestInit = {},
): Promise<T> {
  if (!API_BASE) {
    throw new Error("Real document analysis isn't connected yet. Configure NEXT_PUBLIC_EXPERTOS_API and try again.");
  }

  const headers = new Headers(options.headers);
  headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const text = await response.text();
    let message = `The backend request failed (HTTP ${response.status}).`;
    if (text) {
      try {
        const body = JSON.parse(text) as { error?: { message?: unknown }; detail?: unknown };
        if (typeof body.error?.message === "string") message = body.error.message;
        else if (typeof body.detail === "string") message = body.detail;
      } catch {
        // Keep the explicit HTTP status when the server does not return JSON.
      }
    }
    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

function waitForNextPoll(signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const abort = () => {
      if (timer) clearTimeout(timer);
      reject(new DOMException("The request was cancelled.", "AbortError"));
    };

    if (signal.aborted) {
      abort();
      return;
    }

    timer = setTimeout(() => {
      signal.removeEventListener("abort", abort);
      resolve();
    }, 800);
    signal.addEventListener("abort", abort, { once: true });
  });
}

function isCaseResult(value: unknown): value is CaseResult {
  if (!value || typeof value !== "object") return false;
  const result = value as Partial<CaseResult>;
  return (
    (result.domain === "medical" || result.domain === "tax" || result.domain === "tech") &&
    typeof result.draft_letter === "string" &&
    Array.isArray(result.citations) &&
    result.citations.every((citation: unknown) =>
      Boolean(citation) &&
      typeof citation === "object" &&
      typeof (citation as { page?: unknown }).page === "number" &&
      typeof (citation as { text?: unknown }).text === "string",
    ) &&
    Array.isArray(result.checklist) &&
    result.checklist.every((item: unknown) => typeof item === "string") &&
    typeof result.risk_check === "string"
  );
}

function isAnalysisStatus(value: unknown): value is AnalysisJob["status"] {
  return ["queued", "processing", "completed", "failed", "cancelled"].includes(String(value));
}

export async function analyzeCase(
  domain: Domain,
  rulebook: File,
  caseFile: File,
  token: string,
  signal: AbortSignal,
  onStatus: (status: ProcessingStatus) => void,
): Promise<AnalysisOutcome> {
  if (!API_BASE) {
    throw new Error("Real document analysis isn't connected yet. Configure NEXT_PUBLIC_EXPERTOS_API and try again.");
  }

  onStatus("uploading");
  const body = new FormData();
  body.append("domain", domain);
  body.append("rulebook", rulebook);
  body.append("case", caseFile);

  const uploaded = await request<UploadResponse>("/upload", token, {
    method: "POST",
    body,
    signal,
  });
  if (
    !uploaded.session_id ||
    !uploaded.rulebook?.document_id ||
    !uploaded.case?.document_id ||
    !Number.isInteger(uploaded.case.page_count) ||
    uploaded.case.page_count < 1
  ) {
    throw new Error("The upload response did not include the expected document IDs and a valid case PDF page count.");
  }

  onStatus("submitting");
  let job = await request<AnalysisJob>("/analyze", token, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      domain,
      rulebook_document_id: uploaded.rulebook.document_id,
      case_document_id: uploaded.case.document_id,
    }),
    signal,
  });

  if (!job.job_id || !isAnalysisStatus(job.status)) {
    throw new Error("The analysis response did not match the expected format.");
  }

  while (job.status === "queued" || job.status === "processing") {
    onStatus(job.status);
    await waitForNextPoll(signal);
    job = await request<AnalysisJob>(`/analysis/${encodeURIComponent(job.job_id)}`, token, { signal });
  }

  if (job.status === "failed") {
    throw new Error(job.error?.message || "The backend could not analyze these documents.");
  }
  if (job.status === "cancelled") {
    throw new Error("The backend cancelled this analysis.");
  }
  if (job.status !== "completed" || !isCaseResult(job.result)) {
    throw new Error("The completed analysis did not include a valid result.");
  }

  return {
    result: job.result,
    analysisId: job.job_id,
    sessionId: uploaded.session_id,
    provider: job.provider,
    casePageCount: uploaded.case.page_count,
  };
}

export function getPendingApprovals(token: string, signal: AbortSignal): Promise<ApprovalRecord[]> {
  return request<ApprovalRecord[]>("/approvals", token, { signal });
}

export function getAnalysis(analysisId: string, token: string, signal: AbortSignal): Promise<AnalysisJob> {
  return request<AnalysisJob>(`/analysis/${encodeURIComponent(analysisId)}`, token, { signal });
}

export async function saveDraftVersion(
  analysisId: string,
  token: string,
  content: string,
  tone: string,
): Promise<DraftVersion> {
  const saved = await request<DraftVersion>(`/analysis/${encodeURIComponent(analysisId)}/drafts`, token, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content, tone }),
  });
  if (!saved || typeof saved !== "object" || !Number.isInteger(saved.version) || saved.content !== content) {
    throw new Error("The backend did not confirm the saved draft content.");
  }
  return saved;
}

export async function rewriteTone(
  analysisId: string,
  token: string,
  tone: string,
  currentText: string,
  signal?: AbortSignal,
): Promise<string> {
  const result = await request<{ tone: string; text: string }>(
    `/analysis/${encodeURIComponent(analysisId)}/rewrite-tone`,
    token,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ tone, current_text: currentText }),
      signal,
    },
  );
  if (!result || typeof result.text !== "string" || !result.text.trim()) {
    throw new Error("The backend did not return rewritten text.");
  }
  return result.text;
}

export async function escalateForManager(
  analysisId: string,
  token: string,
  reason: string,
): Promise<ApprovalRecord> {
  const trimmedReason = reason.trim();
  if (!trimmedReason || trimmedReason.length > 500) {
    throw new Error("Enter an escalation reason of 1–500 characters.");
  }
  const approval = await request<ApprovalRecord>(`/analysis/${encodeURIComponent(analysisId)}/escalate`, token, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ reason: trimmedReason }),
  });
  if (
    !approval ||
    typeof approval !== "object" ||
    approval.job_id !== analysisId ||
    approval.status !== "pending" ||
    approval.reason !== trimmedReason
  ) {
    throw new Error("The backend did not confirm this escalation request.");
  }
  return approval;
}

export function submitApprovalDecision(
  analysisId: string,
  token: string,
  approved: boolean,
  note: string | null,
): Promise<ApprovalRecord> {
  return request<ApprovalRecord>(`/analysis/${encodeURIComponent(analysisId)}/approve`, token, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved, note }),
  });
}
