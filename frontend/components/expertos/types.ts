export type Domain = "medical" | "tax" | "tech";

/** Exact shape returned by the backend / AI workflow. */
export interface CaseResult {
  domain: Domain;
  draft_letter: string;
  citations: { page: number; text: string }[];
  checklist: string[];
  risk_check: string;
}

export type AnalysisStatus = "queued" | "processing" | "completed" | "failed" | "cancelled";
export type ProcessingStatus = "uploading" | "submitting" | "queued" | "processing";

export interface UploadResponse {
  session_id: string;
  rulebook: { document_id: string };
  case: { document_id: string; page_count: number };
}

export interface AnalysisJob {
  job_id: string;
  status: AnalysisStatus;
  domain: Domain;
  provider: string;
  result: CaseResult | null;
  error: { code: string; message: string } | null;
}

export interface AnalysisOutcome {
  result: CaseResult;
  analysisId: string;
  sessionId: string;
  provider: string;
  casePageCount: number;
}

export interface DraftVersion {
  version: number;
  tone: string | null;
  content: string;
  created_by: string;
  created_at: string;
}

export interface ApprovalRecord {
  job_id: string;
  status: "pending" | "approved" | "rejected";
  reason: string;
  requested_by: string;
  approved_by: string | null;
  note: string | null;
  created_at: string;
  decided_at: string | null;
}

export type Tone = 0 | 1 | 2 | 3;

export interface CaseSession {
  id: number;
  name: string;
  reference: string;
  result: CaseResult;
  isSample: boolean;
  file?: { name: string; url: string; isPdf: boolean; pageCount?: number };
  backend?: { analysisId: string; sessionId: string; provider: string };
}
