"use client";

import { useAuth } from "@clerk/nextjs";
import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Check, Clock3, LayoutTemplate, RefreshCw, X } from "lucide-react";
import DocumentPanel from "./DocumentPanel";
import DraftPanel from "./DraftPanel";
import Logo from "./Logo";
import { Notice } from "./slots";
import { sampleResult, SAMPLES } from "./data";
import { getAnalysis, getPendingApprovals, isDemoMode, submitApprovalDecision } from "./api";
import type { AnalysisJob, ApprovalRecord, CaseSession, Domain } from "./types";
import s from "../../app/workspace/workspace.module.css";

type ReviewStatus = "pending" | "approved" | "rejected";
type ReviewCase = { id: string; session: CaseSession; status: ReviewStatus; comment: string };

const DEMO_DOMAINS: Domain[] = ["medical", "tax", "tech"];
const STATUS_LABELS: Record<ReviewStatus, string> = {
  pending: "Pending approval",
  approved: "Approved",
  rejected: "Rejected",
};

function createDemoCases(): ReviewCase[] {
  return DEMO_DOMAINS.map((domain, index) => {
    const sample = SAMPLES[domain];
    return {
      id: `demo-${domain}`,
      session: {
        id: index + 1,
        name: sample.name,
        reference: sample.reference,
        result: sampleResult(domain),
        isSample: true,
      },
      status: "pending",
      comment: "",
    };
  });
}

function statusClass(status: ReviewStatus, styles: typeof s) {
  if (status === "approved") return styles.statusApproved;
  if (status === "rejected") return styles.statusRejected;
  return styles.statusPending;
}

function DemoManagerDashboard({ onBackToLive }: { onBackToLive?: () => void }) {
  const [cases, setCases] = useState<ReviewCase[]>(createDemoCases);
  const [selectedId, setSelectedId] = useState("demo-medical");
  const [target, setTarget] = useState<{ page: number; n: number } | null>(null);
  const [mobile, setMobile] = useState<"case" | "work">("work");
  const [feedback, setFeedback] = useState("");
  const selected = cases.find((item) => item.id === selectedId);
  const pendingCount = cases.filter((item) => item.status === "pending").length;

  const updateComment = (comment: string) => {
    if (!selected || selected.status !== "pending") return;
    setCases((items) => items.map((item) => item.id === selected.id ? { ...item, comment } : item));
    setFeedback("");
  };

  const decide = (status: "approved" | "rejected") => {
    if (!selected || selected.status !== "pending") return;
    if (status === "rejected" && !selected.comment.trim()) {
      setFeedback("Add a reason before rejecting this case.");
      return;
    }
    setCases((items) => items.map((item) => item.id === selected.id ? { ...item, status } : item));
    setFeedback(`Demo decision recorded as ${status}. This change is only stored in this page.`);
  };

  return (
    <div className={s.root}>
      <link rel="stylesheet" precedence="default" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..500&family=Manrope:wght@400..700&display=swap" />
      <header className={s.top}>
        <Logo />
        <div className={s.caseName}><b>Manager review</b><small>Demo dashboard</small></div>
        {onBackToLive && <button type="button" className={s.newCase} onClick={onBackToLive}><ArrowLeft size={16} /><span>Backend queue</span></button>}
        <Link className={s.newCase} href="/workspace"><ArrowLeft size={16} /><span>Reviewer workspace</span></Link>
      </header>

      <main className={s.main}>
        <div className={s.managerPage}>
          <div className={s.managerIntro}>
            <span className={s.eyebrow}>Manager approvals · Demo</span>
            <h1>Review cases before they go out.</h1>
            <p>Open a case to inspect its draft, citations and risk notes before recording a decision.</p>
          </div>
          <Notice>
            These are fictional sample cases. Decisions and comments are temporary page state; they are not saved to a server and do not notify anyone.
          </Notice>

          <div className={s.managerLayout}>
            <aside className={s.managerQueue} aria-label="Demo review queue">
              <header className={s.managerQueueHead}>
                <div><h2>Review queue</h2><small>{pendingCount} waiting for approval</small></div>
                <Clock3 size={18} />
              </header>
              <ul className={s.managerQueueList}>
                {cases.map((item) => (
                  <li key={item.id}>
                    <button type="button" className={s.managerQueueItem} aria-pressed={selected?.id === item.id}
                      onClick={() => { setSelectedId(item.id); setTarget(null); setMobile("work"); setFeedback(""); }}>
                      <span className={s.managerQueueTitle}>{item.session.name}</span>
                      <small>{item.session.reference} · {SAMPLES[item.session.result.domain].label}</small>
                      <span className={`${s.reviewStatus} ${statusClass(item.status, s)}`}>{STATUS_LABELS[item.status]}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </aside>

            {selected ? (
              <section key={selected.id} className={s.managerDetail} aria-label="Selected case review">
                <header className={s.managerCaseHead}>
                  <div>
                    <span className={s.eyebrow}>Fictional demo case · {selected.session.reference}</span>
                    <h2>{selected.session.name}</h2>
                  </div>
                  <span className={`${s.reviewStatus} ${statusClass(selected.status, s)}`}>{STATUS_LABELS[selected.status]}</span>
                </header>

                <div className={s.switcher}>
                  <button type="button" aria-pressed={mobile === "case"} onClick={() => setMobile("case")}>Case document</button>
                  <button type="button" aria-pressed={mobile === "work"} onClick={() => setMobile("work")}>Draft and risks</button>
                </div>
                <div className={s.split} data-mobile={mobile}>
                  <DocumentPanel session={selected.session} target={target} showReplace={false} />
                  <DraftPanel session={selected.session} readOnly
                    onCite={(page) => { setTarget({ page, n: Date.now() }); setMobile("case"); }} />
                </div>

                <section className={s.managerDecision} aria-label="Manager decision">
                  <div className={s.managerDecisionHead}>
                    <h3>Manager decision</h3>
                    <span className={`${s.reviewStatus} ${statusClass(selected.status, s)}`}>{STATUS_LABELS[selected.status]}</span>
                  </div>
                  <label>
                    Review comment or rejection reason
                    <textarea value={selected.comment} readOnly={selected.status !== "pending"}
                      placeholder="Add a note about your decision"
                      onChange={(event) => updateComment(event.target.value)} />
                  </label>
                  <small className={s.managerHint}>A reason is required to reject. An approval comment is optional.</small>
                  <div className={s.managerActions}>
                    <button type="button" className={`${s.ghost} ${s.managerReject}`} disabled={selected.status !== "pending"}
                      onClick={() => decide("rejected")}><X size={15} /> Reject case</button>
                    <button type="button" className={s.primary} disabled={selected.status !== "pending"}
                      onClick={() => decide("approved")}><Check size={15} /> Approve case</button>
                  </div>
                  {feedback && <p className={s.managerFeedback} role="status">{feedback}</p>}
                </section>
              </section>
            ) : <Notice>No demo cases are available.</Notice>}
          </div>
        </div>
      </main>
    </div>
  );
}

function LiveManagerDashboard({ onOpenDemo }: { onOpenDemo: () => void }) {
  const { getToken } = useAuth();
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshVersion, setRefreshVersion] = useState(0);
  const [analysis, setAnalysis] = useState<AnalysisJob | null>(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState("");
  const [note, setNote] = useState("");
  const [decisionError, setDecisionError] = useState("");
  const [decisionMessage, setDecisionMessage] = useState("");
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [mobile, setMobile] = useState<"case" | "work">("work");
  const [citationPage, setCitationPage] = useState<number | null>(null);
  const selected = approvals.find((item) => item.job_id === selectedId);
  const pendingCount = approvals.filter((item) => item.status === "pending").length;
  const analysisMatchesSelected = analysis?.job_id === selected?.job_id;
  const reviewSession: CaseSession | null =
    analysisMatchesSelected && analysis?.status === "completed" && analysis.result
      ? {
          id: 0,
          name: `Analysis ${analysis.job_id.slice(0, 8)}`,
          reference: `CASE-${analysis.job_id.slice(0, 8).toUpperCase()}`,
          result: analysis.result,
          isSample: false,
        }
      : null;

  useEffect(() => {
    const controller = new AbortController();
    let active = true;

    const load = async () => {
      setLoading(true);
      setError("");
      try {
        const token = await getToken();
        if (!token) throw new Error("Your sign-in session has expired. Sign in again to view approvals.");
        const items = await getPendingApprovals(token, controller.signal);
        if (active) {
          setApprovals(items);
          setSelectedId((current) => current && items.some((item) => item.job_id === current) ? current : items[0]?.job_id ?? null);
        }
      } catch (reason) {
        if (active && !controller.signal.aborted) {
          setApprovals([]);
          setSelectedId(null);
          setError(reason instanceof Error ? reason.message : "Could not load manager approvals.");
        }
      } finally {
        if (active) setLoading(false);
      }
    };

    void load();
    return () => {
      active = false;
      controller.abort();
    };
  }, [getToken, refreshVersion]);

  useEffect(() => {
    if (!selected) {
      setAnalysis(null);
      setAnalysisError("");
      setAnalysisLoading(false);
      return;
    }

    const controller = new AbortController();
    let active = true;
    setAnalysis(null);
    setAnalysisError("");
    setAnalysisLoading(true);
    setNote(selected.note ?? "");
    setDecisionError("");
    setDecisionMessage("");
    setCitationPage(null);

    const loadAnalysis = async () => {
      try {
        const token = await getToken();
        if (!token) throw new Error("Your sign-in session has expired. Sign in again to review this case.");
        const job = await getAnalysis(selected.job_id, token, controller.signal);
        if (job.job_id !== selected.job_id) throw new Error("The backend returned a different analysis than the selected request.");
        if (active) setAnalysis(job);
      } catch (reason) {
        if (active && !controller.signal.aborted) {
          setAnalysisError(reason instanceof Error ? reason.message : "Could not load this analysis.");
        }
      } finally {
        if (active) setAnalysisLoading(false);
      }
    };

    void loadAnalysis();
    return () => {
      active = false;
      controller.abort();
    };
  }, [getToken, refreshVersion, selected?.job_id]);

  const decide = async (approved: boolean) => {
    if (!selected || !reviewSession || analysis?.provider === "mock" || selected.status !== "pending" || decisionBusy) return;
    const trimmedNote = note.trim();
    if (!approved && !trimmedNote) {
      setDecisionError("Add a reason before rejecting this case.");
      setDecisionMessage("");
      return;
    }

    setDecisionBusy(true);
    setDecisionError("");
    setDecisionMessage("");
    try {
      const token = await getToken();
      if (!token) throw new Error("Your sign-in session has expired. Sign in again, then retry.");
      const expectedStatus = approved ? "approved" : "rejected";
      const result = await submitApprovalDecision(
        selected.job_id,
        token,
        approved,
        trimmedNote || null,
      );
      if (result.job_id !== selected.job_id || result.status !== expectedStatus) {
        throw new Error("The backend did not confirm the requested decision.");
      }
      setApprovals((items) => items.map((item) => item.job_id === result.job_id ? result : item));
      setDecisionMessage(`The backend recorded this case as ${result.status}.`);
    } catch (reason) {
      setDecisionError(reason instanceof Error ? reason.message : "The backend could not record this decision.");
    } finally {
      setDecisionBusy(false);
    }
  };

  const canDecide = Boolean(analysisMatchesSelected && analysis?.provider !== "mock" && reviewSession && selected?.status === "pending" && !analysisLoading && !decisionBusy);

  return (
    <div className={s.root}>
      <link rel="stylesheet" precedence="default" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..500&family=Manrope:wght@400..700&display=swap" />
      <header className={s.top}>
        <Logo />
        <div className={s.caseName}><b>Manager review</b><small>Connected to backend</small></div>
        <button type="button" className={s.newCase} onClick={onOpenDemo}><LayoutTemplate size={16} /><span>Open demo review</span></button>
        <Link className={s.newCase} href="/workspace"><ArrowLeft size={16} /><span>Reviewer workspace</span></Link>
      </header>

      <main className={s.main}>
        <div className={s.managerPage}>
          <div className={s.managerIntro}>
            <span className={s.eyebrow}>Manager approvals · Backend queue</span>
            <h1>Review cases before they go out.</h1>
            <p>Pending requests come from the connected ExpertOS backend.</p>
          </div>
          <Notice>
            The analysis endpoint is scoped to the uploading user. This dashboard loads review details when the signed-in manager is authorized to access them, and keeps decisions disabled if it cannot load them. The backend does not provide a manager source-PDF route.
          </Notice>

          <div className={s.managerLayout}>
            <aside className={s.managerQueue} aria-label="Backend review queue">
              <header className={s.managerQueueHead}>
                <div><h2>Review queue</h2><small>{pendingCount} pending approval{pendingCount === 1 ? "" : "s"}</small></div>
                <button type="button" className={s.iconBtn} aria-label="Refresh manager queue" disabled={decisionBusy} onClick={() => setRefreshVersion((version) => version + 1)}><RefreshCw size={16} /></button>
              </header>
              {loading && <Notice>Loading pending approvals…</Notice>}
              {!loading && error && <Notice kind="error">{error}</Notice>}
              {!loading && !error && approvals.length === 0 && <Notice>No cases are waiting for approval.</Notice>}
              <ul className={s.managerQueueList}>
                {approvals.map((item) => (
                  <li key={item.job_id}>
                    <button type="button" className={s.managerQueueItem} aria-pressed={selected?.job_id === item.job_id} disabled={decisionBusy}
                      onClick={() => {
                        if (selected?.job_id === item.job_id) return;
                        setSelectedId(item.job_id);
                        setAnalysis(null);
                        setAnalysisError("");
                        setAnalysisLoading(true);
                        setNote(item.note ?? "");
                        setDecisionError("");
                        setDecisionMessage("");
                        setMobile("work");
                        setCitationPage(null);
                      }}>
                      <span className={s.managerQueueTitle}>Analysis {item.job_id.slice(0, 8)}</span>
                      <small>{item.reason}</small>
                      <span className={`${s.reviewStatus} ${statusClass(item.status, s)}`}>{STATUS_LABELS[item.status]}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </aside>

            {selected ? (
              <section key={selected.job_id} className={s.managerDetail} aria-label="Selected backend approval">
                <header className={s.managerCaseHead}>
                  <div>
                    <span className={s.eyebrow}>Backend approval request</span>
                    <h2>Analysis {selected.job_id.slice(0, 8)}</h2>
                  </div>
                  <span className={`${s.reviewStatus} ${statusClass(selected.status, s)}`}>{STATUS_LABELS[selected.status]}</span>
                </header>
                <div className={s.switcher}>
                  <button type="button" aria-pressed={mobile === "case"} onClick={() => setMobile("case")}>Request details</button>
                  <button type="button" aria-pressed={mobile === "work"} onClick={() => setMobile("work")}>Draft, citations and risk</button>
                </div>
                <div className={s.split} data-mobile={mobile}>
                  <section className={s.docPanel} aria-label="Manager request details">
                    <header className={s.panelHead}><h2>Review request</h2></header>
                    <div className={s.docScroll}>
                      <span className={s.eyebrow}>Escalation reason</span>
                      <p>{selected.reason}</p>
                      {analysisMatchesSelected && analysis?.provider === "mock" && <Notice kind="error">This backend result came from its mock provider, not an actual analysis of the uploaded files. Decisions are disabled for mock output.</Notice>}
                      <Notice>The backend does not currently provide managers access to the uploaded source PDF.</Notice>
                      {citationPage !== null && <Notice>Citation refers to source PDF page {citationPage}; the source document is unavailable through this API.</Notice>}
                    </div>
                  </section>
                  {reviewSession ? (
                    <DraftPanel session={reviewSession} readOnly
                      onCite={(page) => { setCitationPage(page); setMobile("case"); }} />
                  ) : (
                    <section className={s.workPanel} aria-label="Analysis details">
                      <header className={s.panelHead}><h2>Analysis details</h2></header>
                      <div className={s.workScroll}>
                        {analysisLoading
                          ? <Notice>Loading the analysis from the backend…</Notice>
                          : analysisError
                            ? <Notice kind="error">{analysisError}</Notice>
                            : analysis
                              ? <Notice kind="error">The backend returned status “{analysis.status}” without a completed review result.</Notice>
                              : <Notice>Select a request to load its analysis.</Notice>}
                      </div>
                    </section>
                  )}
                </div>
                <section className={s.managerDecision} aria-label="Manager decision">
                  <div className={s.managerDecisionHead}>
                    <h3>Manager decision</h3>
                    <span className={`${s.reviewStatus} ${statusClass(selected.status, s)}`}>{STATUS_LABELS[selected.status]}</span>
                  </div>
                  <label>
                    Review comment or rejection reason
                    <textarea value={note} readOnly={!canDecide || selected.status !== "pending"} maxLength={500}
                      placeholder="Add a note about your decision"
                      onChange={(event) => { setNote(event.target.value); setDecisionError(""); setDecisionMessage(""); }} />
                  </label>
                  <small className={s.managerHint}>A reason is required to reject. An approval comment is optional. Decisions are sent to the backend.</small>
                  <div className={s.managerActions}>
                    <button type="button" className={`${s.ghost} ${s.managerReject}`} disabled={!canDecide}
                      onClick={() => { void decide(false); }}><X size={15} /> Reject case</button>
                    <button type="button" className={s.primary} disabled={!canDecide}
                      onClick={() => { void decide(true); }}><Check size={15} /> Approve case</button>
                  </div>
                  {decisionError && <p className={s.managerFeedback} role="alert">{decisionError}</p>}
                  {decisionMessage && <p className={s.managerFeedback} role="status">{decisionMessage}</p>}
                </section>
              </section>
            ) : !loading && !error ? <Notice>Select a pending request to see its escalation reason.</Notice> : null}
          </div>
        </div>
      </main>
    </div>
  );
}

export default function ManagerDashboard() {
  const [showDemo, setShowDemo] = useState(false);
  if (isDemoMode || showDemo) {
    return <DemoManagerDashboard onBackToLive={isDemoMode ? undefined : () => setShowDemo(false)} />;
  }
  return <LiveManagerDashboard onOpenDemo={() => setShowDemo(true)} />;
}
