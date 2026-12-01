"use client";
import { useEffect, useRef, useState } from "react";
import { useAuth, useClerk, useUser } from "@clerk/nextjs";
import Link from "next/link";
import { ChevronDown, FilePlus2, HeartPulse, Landmark, Cpu, LayoutTemplate, FileText, PenLine, LogOut } from "lucide-react";
import Logo from "../../components/expertos/Logo";
import UploadView from "../../components/expertos/UploadView";
import Processing from "../../components/expertos/Processing";
import DocumentPanel from "../../components/expertos/DocumentPanel";
import DraftPanel from "../../components/expertos/DraftPanel";
import AlertBanner from "../../components/expertos/AlertBanner";
import { analyzeCase, isDemoMode } from "../../components/expertos/api";
import { SAMPLES, sampleResult } from "../../components/expertos/data";
import { Notice } from "../../components/expertos/slots";
import type { CaseSession, Domain, ProcessingStatus } from "../../components/expertos/types";
import s from "./workspace.module.css";

const DOMAINS: [Domain, typeof Cpu][] = [["medical", HeartPulse], ["tax", Landmark], ["tech", Cpu]];
const sampleSession = (d: Domain): CaseSession => ({ id: Date.now(), name: SAMPLES[d].name, reference: SAMPLES[d].reference, result: sampleResult(d), isSample: true });
const API_BASE = (process.env.NEXT_PUBLIC_EXPERTOS_API ?? "http://localhost:8000/api/v1").replace(/\/+$/, "");
const DEMO_JOB_ID = "123e4567-e89b-12d3-a456-426614174000";

export default function WorkspacePage() {
  const { getToken } = useAuth();
  const { user } = useUser();
  const { signOut } = useClerk();
  const profileName = user?.fullName || user?.primaryEmailAddress?.emailAddress || "Account";
  const profileInitials = user
    ? `${user.firstName?.[0] ?? ""}${user.lastName?.[0] ?? ""}`.toUpperCase() ||
      user.primaryEmailAddress?.emailAddress?.[0]?.toUpperCase() ||
      "?"
    : "?";
  const [domain, setDomain] = useState<Domain>("medical");
  const [view, setView] = useState<"upload" | "processing" | "workspace">("upload");
  const [processingStatus, setProcessingStatus] = useState<ProcessingStatus>("uploading");
  const [session, setSession] = useState<CaseSession | null>(null);
  const [rulebook, setRulebook] = useState<File | null>(null);
  const [caseFile, setCaseFile] = useState<File | null>(null);
  const [approved, setApproved] = useState(false);
  const [showAlert, setShowAlert] = useState(false);
  const [error, setError] = useState("");
  const [target, setTarget] = useState<{ page: number; n: number } | null>(null);
  const [mobile, setMobile] = useState<"case" | "work">("work");
  const [menu, setMenu] = useState(false);
  const request = useRef<AbortController | null>(null);
  const url = session?.file?.url;

  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  useEffect(() => () => request.current?.abort(), []);

  const open = (next: CaseSession) => { setSession(next); setApproved(false); setTarget(null); setError(""); setView("workspace"); };
  const reset = () => { request.current?.abort(); setSession(null); setRulebook(null); setCaseFile(null); setApproved(false); setShowAlert(false); setError(""); setProcessingStatus("uploading"); setView("upload"); setMenu(false); };
  const confirmReset = () => { if (!session || window.confirm("Start over? Edits to the current case will be lost.")) reset(); };
  const pick = (d: Domain) => {
    if (d === domain) return;
    if (view === "processing") return;
    if (session && !window.confirm("Switching domain closes the current case. Continue?")) return;
    setDomain(d);
    if (session) { if (session.isSample) open(sampleSession(d)); else reset(); }
  };

  const start = async (rulebook: File, caseFile: File) => {
    const controller = new AbortController();
    request.current = controller;
    setError(""); setProcessingStatus("uploading"); setView("processing");
    try {
      const token = await getToken();
      if (!token) throw new Error("Your sign-in session has expired. Sign in again, then retry.");
      const outcome = await analyzeCase(domain, rulebook, caseFile, token, controller.signal, setProcessingStatus);
      if (controller.signal.aborted) return;
      open({
        id: Date.now(),
        name: caseFile.name.replace(/\.\w+$/, ""),
        reference: `CASE-${outcome.analysisId.slice(0, 8).toUpperCase()}`,
        result: outcome.result,
        isSample: false,
        backend: { analysisId: outcome.analysisId, sessionId: outcome.sessionId, provider: outcome.provider },
        file: {
          name: caseFile.name,
          url: URL.createObjectURL(caseFile),
          isPdf: /\.pdf$/i.test(caseFile.name),
          pageCount: outcome.casePageCount,
        },
      });
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(e instanceof Error ? e.message : "Analysis failed."); setView("upload");
    }
  };

  const handleEscalate = async () => {
    const jobId = session?.backend?.analysisId ?? DEMO_JOB_ID;
    try {
      await fetch(`${API_BASE}/analysis/${encodeURIComponent(jobId)}/escalate`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "x-dev-user": "m1-frontend",
          "x-dev-role": "manager",
        },
        body: JSON.stringify({ reason: "High value claim" }),
      });
    } catch (error) {
      console.error(error);
    } finally {
      /* fetch only rejects on network errors; the banner must show even on a 4xx/5xx. */
      setShowAlert(true);
    }
  };

  return (
    <div className={s.root}>
      <div className={s.alertSlot}>
        <AlertBanner show={showAlert} onClose={() => setShowAlert(false)} />
      </div>
      {/* React 19 hoists this. Offline, the serif/sans fallbacks apply. */}
      <link rel="stylesheet" precedence="default" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..500&family=Manrope:wght@400..700&display=swap" />
      <header className={s.top}>
        <Logo />
        <div className={s.domains} role="group" aria-label="Domain">
          {DOMAINS.map(([d, Icon]) => (
            <button key={d} type="button" aria-pressed={domain === d} disabled={view === "processing"} onClick={() => pick(d)}><Icon size={15} /><span>{SAMPLES[d].label}</span></button>
          ))}
        </div>
        <div className={s.caseName}>
          <b>{session?.name ?? "Untitled case"}</b>
          <small className={approved ? s.green : ""}>{view === "processing" ? "Analyzing" : !session ? "Awaiting documents" : approved ? "Approved" : "In review"}</small>
        </div>
        <button type="button" className={s.newCase} onClick={confirmReset}><FilePlus2 size={16} /><span>New case</span></button>
        <div className={s.profile} onBlur={(e) => !e.currentTarget.contains(e.relatedTarget as Node) && setMenu(false)} onKeyDown={(e) => e.key === "Escape" && setMenu(false)}>
          <button type="button" aria-expanded={menu} aria-label="Account menu" onClick={() => setMenu(!menu)}><i>{profileInitials}</i><ChevronDown size={14} /></button>
          {menu && (
            <div className={s.menu}>
              <p><b>{profileName}</b><small>{isDemoMode ? "Demo mode · sample AI output" : "Connected to backend"}</small></p>
              <Link className={s.menuLink} href="/workspace/manager" onClick={() => setMenu(false)}>Manager approvals{isDemoMode ? " (demo)" : ""}</Link>
              <button type="button" onClick={() => { if (!session || window.confirm("Replace the current case with the sample?")) open(sampleSession(domain)); setMenu(false); }}><LayoutTemplate size={15} /> Open sample case</button>
              <button type="button" onClick={confirmReset}><FilePlus2 size={15} /> Start a new case</button>
              <button type="button" onClick={() => { void signOut({ redirectUrl: "/sign-in" }); }}><LogOut size={15} /> Sign out</button>
            </div>
          )}
        </div>
      </header>

      <main className={s.main}>
        {view === "upload" && <UploadView key={domain} domain={domain} error={error} rulebook={rulebook} caseFile={caseFile}
          onRulebookChange={setRulebook} onCaseFileChange={setCaseFile} onStart={start} onSample={() => open(sampleSession(domain))} />}
        {view === "processing" && <Processing status={processingStatus} onCancel={reset} />}
        {view === "workspace" && session && (<>
          {isDemoMode && <div className={s.demo}><Notice>Demo mode: this is fictional sample content, not an analysis of uploaded files.</Notice></div>}
          {session.backend?.provider === "mock" && <div className={s.demo}><Notice kind="error">The backend returned mock output. It is not analysis of your uploaded documents; do not rely on it for a real case.</Notice></div>}
          <div className={s.switcher}>
            <button type="button" aria-pressed={mobile === "case"} onClick={() => setMobile("case")}><FileText size={15} /> The case</button>
            <button type="button" aria-pressed={mobile === "work"} onClick={() => setMobile("work")}><PenLine size={15} /> AI workspace</button>
          </div>
          <div className={s.split} data-mobile={mobile} key={session.id}>
            <DocumentPanel session={session} target={target} onReplace={confirmReset} />
            <DraftPanel session={session}
              onApproval={(ok) => { setApproved(ok); if (ok) setShowAlert(true); }}
              onEscalate={() => setShowAlert(true)}
              onDemoEscalate={handleEscalate}
              onCite={(page) => { setTarget({ page, n: Date.now() }); setMobile("case"); }} />
          </div>
        </>)}
      </main>
    </div>
  );
}
