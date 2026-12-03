"use client";
import { useEffect, useRef, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { AlertTriangle, Check, Copy, Download, FastForward, ListChecks, PenLine, Printer, Quote, Share2, ShieldCheck, X } from "lucide-react";
import type { CaseSession, Tone } from "./types";
import { SAMPLES } from "./data";
import { ApprovalAlert, NOTIFY_ON_APPROVAL, Notice, ToneControl, TONES } from "./slots";
import { escalateForManager, rewriteTone, saveDraftVersion } from "./api";
import s from "../../app/workspace/workspace.module.css";

type Tab = "draft" | "risk" | "plan";

export default function DraftPanel({ session, onCite, onApproval, onEscalate, onDemoEscalate, readOnly = false }: {
  session: CaseSession; onCite: (page: number) => void; onApproval?: (ok: boolean) => void; onEscalate?: () => void; onDemoEscalate?: () => void; readOnly?: boolean;
}) {
  const { getToken } = useAuth();
  const { result, isSample } = session;
  /* Each tone keeps its own text, so switching never discards edits. */
  const [drafts, setDrafts] = useState<string[]>(() => isSample ? [...SAMPLES[result.domain].tones] : TONES.map(() => result.draft_letter));
  const [tone, setTone] = useState<Tone>(1);
  const [tab, setTab] = useState<Tab>("draft");
  const [shown, setShown] = useState(0);
  const [done, setDone] = useState<boolean[]>(() => result.checklist.map(() => false));
  const [riskSeen, setRiskSeen] = useState(false);
  const [approved, setApproved] = useState(false);
  const [dialog, setDialog] = useState(false);
  const [alert, setAlert] = useState(false);
  const [copied, setCopied] = useState("");
  const [sharingStory, setSharingStory] = useState(false);
  const [shareSuccess, setShareSuccess] = useState(false);
  const [saving, setSaving] = useState(false);
  const [savedVersion, setSavedVersion] = useState<number | null>(null);
  const [demoSaved, setDemoSaved] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [escalationOpen, setEscalationOpen] = useState(false);
  const [escalationReason, setEscalationReason] = useState("");
  const [escalating, setEscalating] = useState(false);
  const [escalated, setEscalated] = useState(false);
  const [escalationError, setEscalationError] = useState("");
  const [rewriting, setRewriting] = useState(false);
  const [rewriteError, setRewriteError] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);
  const shareTimer = useRef<number | null>(null);
  const rewriteRequest = useRef<AbortController | null>(null);
  const demoDraftKey = `expertos:demo-draft:${session.reference}`;

  const text = drafts[tone];
  const streaming = !readOnly && shown < result.draft_letter.length && tone === 1;
  const ticked = done.filter(Boolean).length;
  const allTicked = ticked === done.length;
  const ready = !streaming && !rewriting && riskSeen && allTicked && text.trim().length > 0;

  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return setShown(result.draft_letter.length);
    const t = setInterval(() => setShown((n) => { if (n >= result.draft_letter.length) clearInterval(t); return n + 4; }), 18);
    return () => clearInterval(t);
  }, [result.draft_letter]);

  useEffect(() => () => {
    if (shareTimer.current !== null) window.clearTimeout(shareTimer.current);
  }, []);

  useEffect(() => () => rewriteRequest.current?.abort(), []);

  useEffect(() => {
    if (!isSample || readOnly) return;
    try {
      const stored = window.localStorage.getItem(demoDraftKey);
      if (!stored) return;
      const parsed: unknown = JSON.parse(stored);
      if (!Array.isArray(parsed) || parsed.length !== TONES.length || !parsed.every((draft): draft is string => typeof draft === "string")) {
        throw new Error("Saved draft data is invalid.");
      }
      setDrafts(parsed);
      setDemoSaved(true);
    } catch {
      setSaveError("A saved demo draft could not be loaded from this browser. Saving again will replace it.");
    }
  }, [demoDraftKey, isSample, readOnly]);

  useEffect(() => {
    const el = area.current;
    if (!el) return;
    const fit = () => { el.style.height = "0"; el.style.height = `${el.scrollHeight}px`; };
    fit();
    window.addEventListener("resize", fit);
    return () => window.removeEventListener("resize", fit);
  }, [text, tab, streaming]);

  const revoke = () => { setAlert(false); setApproved(false); onApproval?.(false); };
  const approve = async () => {
    if (session.backend && !readOnly && session.backend.provider !== "mock" && !escalated) {
      try {
        const token = await getToken();
        if (token) {
          await escalateForManager(session.backend.analysisId, token, "Approved and ready for export");
          setEscalated(true);
          onEscalate?.();
        }
      } catch {
        /* Already escalated (409) or offline: approval still proceeds. */
      }
    }
    setApproved(true); onApproval?.(true); setDialog(true); setAlert(NOTIFY_ON_APPROVAL);
  };
  const download = () => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    a.download = `${session.reference}-letter.txt`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setCopied("Copied"); } catch { setCopied("Copy blocked"); }
    setTimeout(() => setCopied(""), 1800);
  };

  const shareSuccessStory = () => {
    if (sharingStory || shareTimer.current !== null) return;
    setShareSuccess(false);
    setSharingStory(true);
    shareTimer.current = window.setTimeout(() => {
      setSharingStory(false);
      setShareSuccess(true);
      shareTimer.current = null;
    }, 1000);
  };

  const saveDraft = async () => {
    if (!session.backend || readOnly || saving || streaming) return;
    if (!text.trim()) {
      setSaveError("Enter draft text before saving.");
      return;
    }
    setSaving(true);
    setSavedVersion(null);
    setSaveError("");
    try {
      const token = await getToken();
      if (!token) throw new Error("Your sign-in session has expired. Sign in again, then retry.");
      const saved = await saveDraftVersion(session.backend.analysisId, token, text, TONES[tone]);
      setSavedVersion(saved.version);
    } catch (reason) {
      setSaveError(reason instanceof Error ? reason.message : "The backend could not save this draft.");
    } finally {
      setSaving(false);
    }
  };

  const saveDemoDraft = () => {
    if (!isSample || readOnly || streaming) return;
    setSaveError("");
    try {
      window.localStorage.setItem(demoDraftKey, JSON.stringify(drafts));
      setDemoSaved(true);
    } catch {
      setDemoSaved(false);
      setSaveError("This browser could not save the demo draft. Check its local storage settings and try again.");
    }
  };

  const changeTone = async (next: Tone) => {
    if (next === tone) return;
    const source = drafts[tone];
    setTone(next);
    revoke();
    setSavedVersion(null);
    setDemoSaved(false);
    setSaveError("");
    setRewriteError("");

    // Sample drafts are prewritten; only the connected backend can rephrase.
    if (!session.backend || isSample || readOnly) return;

    rewriteRequest.current?.abort();
    const controller = new AbortController();
    rewriteRequest.current = controller;
    setRewriting(true);
    try {
      const token = await getToken();
      if (!token) throw new Error("Your sign-in session has expired. Sign in again, then retry.");
      const rewritten = await rewriteTone(session.backend.analysisId, token, TONES[next], source, controller.signal);
      if (controller.signal.aborted) return;
      setDrafts((prev) => prev.map((d, i) => (i === next ? rewritten : d)));
      setSavedVersion(null);
      setDemoSaved(false);
    } catch (reason) {
      if (controller.signal.aborted || (reason instanceof DOMException && reason.name === "AbortError")) return;
      setRewriteError(reason instanceof Error ? reason.message : "The backend could not rewrite this draft.");
    } finally {
      if (rewriteRequest.current === controller) setRewriting(false);
    }
  };

  const escalate = async () => {
    if (!session.backend || readOnly || session.backend.provider === "mock" || escalating) return;
    const reason = escalationReason.trim();
    if (!reason) {
      setEscalationError("Enter a reason before sending this case to a manager.");
      return;
    }

    setEscalating(true);
    setEscalationError("");
    try {
      const token = await getToken();
      if (!token) throw new Error("Your sign-in session has expired. Sign in again, then retry.");
      await escalateForManager(session.backend.analysisId, token, reason);
      setEscalated(true);
      onEscalate?.();
      setEscalationOpen(false);
      setEscalationReason("");
    } catch (reasonError) {
      setEscalationError(reasonError instanceof Error ? reasonError.message : "The backend could not escalate this case.");
    } finally {
      setEscalating(false);
    }
  };

  useEffect(() => {
    if (!dialog && !escalationOpen) return;
    const esc = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      setDialog(false);
      if (!escalating) setEscalationOpen(false);
    };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [dialog, escalationOpen, escalating]);

  const tabs: [Tab, string, React.ReactNode, string][] = [
    ["draft", "Draft", <PenLine key="i" size={15} />, ""],
    ["risk", "Risk Check", <ShieldCheck key="i" size={15} />, riskSeen ? "✓" : "!"],
    ["plan", "Action Plan", <ListChecks key="i" size={15} />, `${ticked}/${done.length}`],
  ];

  const checklist = (
    <div className={s.plan}>
      <div className={s.planHead}><h3>Action plan</h3><span>{ticked} of {done.length} complete</span></div>
      <span className={s.bar}><i style={{ width: `${done.length ? (ticked / done.length) * 100 : 100}%` }} /></span>
      <ul>
        {result.checklist.map((item, i) => (
          <li key={i}><label>
            <input type="checkbox" checked={done[i]} disabled={readOnly} onChange={() => { setDone(done.map((d, j) => j === i ? !d : d)); revoke(); }} />
            <span>{item}</span>
          </label></li>
        ))}
      </ul>
    </div>
  );

  return (
    <section className={s.workPanel} aria-label="AI workspace">
      <header className={s.panelHead}>
        <div className={s.tabs} role="tablist">
          {tabs.map(([id, label, icon, badge]) => (
            <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? s.on : ""} onClick={() => setTab(id)}>
              {icon}{label}{badge && <small>{badge}</small>}
            </button>
          ))}
        </div>
        <span className={`${s.status} ${approved ? s.approved : ""}`}>{approved ? "Approved by you" : streaming ? "Drafting…" : "Needs your review"}</span>
      </header>

      <div className={s.workScroll}>
        <div className={s.fade} role="tabpanel" hidden={tab !== "draft"}>
            {!readOnly && <div className={s.controls}>
              <ToneControl disabled={streaming || rewriting} onChange={(t) => { void changeTone(t); }} />
              <div className={s.draftActions}>
                {session.backend ? (
                  <button type="button" className={s.ghost} disabled={saving || streaming || !text.trim()}
                    onClick={() => { void saveDraft(); }}>{saving ? "Saving…" : savedVersion === null ? "Save draft" : `Saved v${savedVersion}`}</button>
                ) : isSample && (
                  <button type="button" className={s.ghost} disabled={streaming}
                    onClick={saveDemoDraft}>{demoSaved ? "Saved locally" : "Save locally"}</button>
                )}
                {session.backend && session.backend.provider !== "mock" && <button type="button" className={s.ghost}
                  disabled={escalated || escalating} onClick={() => { setEscalationError(""); setEscalationOpen(true); }}>
                  {escalating ? "Sending…" : escalated ? "Sent to manager" : "Escalate to manager"}
                </button>}
                <button type="button" className={`${s.ghost} ${s.shareStoryButton}`}
                  disabled={sharingStory} aria-busy={sharingStory}
                  onClick={shareSuccessStory}>
                  {sharingStory ? <span className={s.shareSpinner} aria-hidden="true" /> : <Share2 size={14} />}
                  {sharingStory ? "Sharing…" : "Share Success Story"}
                </button>
                {streaming
                  ? <button type="button" className={s.ghost} onClick={() => setShown(result.draft_letter.length)}><FastForward size={14} /> Skip animation</button>
                  : <button type="button" className={s.ghost} onClick={copy}><Copy size={14} /> {copied || "Copy"}</button>}
              </div>
            </div>}
            <div aria-live="polite">
              {savedVersion !== null && <Notice>Draft saved to the backend as version {savedVersion}.</Notice>}
              {demoSaved && isSample && <Notice>Demo draft saved in this browser only; it was not sent to a backend.</Notice>}
              {saveError && <Notice kind="error">{saveError}</Notice>}
              {escalated && <Notice>Your manager review request was confirmed by the backend.</Notice>}
              {shareSuccess && <div className={s.shareSuccessToast} role="status">
                <span>Demo: Success story shared via Bitsbee Hooks!</span>
                <a href="https://bitsb.ee/rakesh.kumar.shah" target="_blank" rel="noopener noreferrer">View Bitsbee Profile</a>
              </div>}
            </div>
            {!readOnly && !isSample && rewriting && <Notice>Rewriting this draft in a {TONES[tone]} tone…</Notice>}
            {!readOnly && !isSample && rewriteError && <Notice kind="error">{rewriteError}</Notice>}
            {!readOnly && isSample && <Notice>Sample tone choices use prewritten demo drafts; they do not call AI.</Notice>}
            <article className={`${s.letter} ${approved ? s.letterApproved : ""}`}>
              <div className={s.letterMeta}><span>{TONES[tone]} draft · Ref. {session.reference}</span><span>{readOnly ? "Read only" : streaming ? "AI is writing" : "Editable"}</span></div>
              {streaming
                ? <div className={s.stream} aria-busy="true">{text.slice(0, shown)}<i /></div>
                : <textarea key={tone} ref={area} value={text} readOnly={readOnly || saving || rewriting} aria-label="Letter draft" onChange={(e) => { setDrafts(drafts.map((d, i) => i === tone ? e.target.value : d)); setSavedVersion(null); setDemoSaved(false); setSaveError(""); revoke(); }} />}
            </article>
            <div className={s.sources}>
              <span className={s.eyebrow}>Check the sources</span>
              {result.citations.map((c, i) => (
                <button key={i} type="button" onClick={() => onCite(c.page)}><Quote size={14} /><span>{c.text}</span><b>p. {c.page}</b></button>
              ))}
            </div>
            {tab === "draft" && checklist}
        </div>

        {tab !== "draft" && <div key={tab} className={s.fade} role="tabpanel">

          {tab === "risk" && (
            <div className={s.risk}>
              <div className={s.riskHero}>
                <div className={s.gauge} aria-hidden="true"><AlertTriangle size={26} /></div>
                <div><span className={s.eyebrow}>Potential weakness</span><h3>{riskSeen ? "Reviewed by you" : "Needs your judgement"}</h3></div>
              </div>
              <div className={s.meter} aria-hidden="true"><i className={riskSeen ? s.meterOk : ""} /></div>
              <p>{result.risk_check || "No risk notes were returned. Check the draft yourself before approving."}</p>
              <label className={s.confirm}>
                <input type="checkbox" checked={riskSeen} disabled={readOnly} onChange={() => { setRiskSeen(!riskSeen); revoke(); }} />
                <span>I have read this risk and decided how to handle it.</span>
              </label>
              <button type="button" className={s.ghost} onClick={() => setTab("draft")}><PenLine size={14} /> Revise the draft</button>
            </div>
          )}

          {tab === "plan" && checklist}
        </div>}
      </div>

      {!readOnly && <footer className={s.approveBar}>
        <ol>
          <li className={riskSeen ? s.met : ""}><button type="button" onClick={() => setTab("risk")}><i>{riskSeen && <Check size={11} />}</i>Review risk</button></li>
          <li className={allTicked ? s.met : ""}><button type="button" onClick={() => setTab("plan")}><i>{allTicked && <Check size={11} />}</i>Complete actions</button></li>
          <li className={approved ? s.met : ""}><span><i>{approved && <Check size={11} />}</i>Your approval</span></li>
        </ol>
        <div className={s.draftActions}>
          {!session.backend && onDemoEscalate && (
            <button type="button" className={s.ghost} onClick={onDemoEscalate}>Escalate to Manager</button>
          )}
          <button type="button" className={s.primary} disabled={!ready} onClick={approved ? () => setDialog(true) : approve}>
            <ShieldCheck size={16} />{approved ? "Export" : "Approve & Export"}
          </button>
        </div>
      </footer>}

      <pre className={s.printOnly}>{approved ? text : ""}</pre>

      <ApprovalAlert show={alert} onClose={() => setAlert(false)} />

      {dialog && (
        <div className={s.overlay} onClick={() => setDialog(false)}>
          <div className={s.modal} role="dialog" aria-modal="true" aria-label="Export approved letter" onClick={(e) => e.stopPropagation()}>
            <button type="button" className={`${s.iconBtn} ${s.close}`} aria-label="Close" autoFocus onClick={() => setDialog(false)}><X size={16} /></button>
            <svg className={s.seal} viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="34" /><path d="M25 41l10 10 21-22" /></svg>
            <h2>Approved and ready</h2>
            <p>You approved the {TONES[tone].toLowerCase()} version of {session.reference}. Choose how to export it.</p>
            <button type="button" className={s.primary} onClick={download}><Download size={16} /> Download text file</button>
            <button type="button" className={s.ghost} onClick={() => window.print()}><Printer size={15} /> Print or save as PDF</button>
          </div>
        </div>
      )}

      {escalationOpen && (
        <div className={s.overlay} onClick={() => !escalating && setEscalationOpen(false)}>
          <form className={`${s.modal} ${s.escalationModal}`} role="dialog" aria-modal="true" aria-labelledby="escalation-title"
            onClick={(e) => e.stopPropagation()} onSubmit={(e) => { e.preventDefault(); void escalate(); }}>
            <button type="button" className={`${s.iconBtn} ${s.close}`} aria-label="Close" disabled={escalating}
              onClick={() => setEscalationOpen(false)}><X size={16} /></button>
            <h2 id="escalation-title">Escalate to manager</h2>
            <p>Give the manager a reason to review this case. The request is sent to the connected backend.</p>
            <label className={s.escalationForm}>
              Escalation reason
              <textarea value={escalationReason} maxLength={500} required autoFocus
                onChange={(e) => { setEscalationReason(e.target.value); setEscalationError(""); }}
                placeholder="Explain why this case needs manager review" />
              <small>{escalationReason.length}/500</small>
            </label>
            {escalationError && <Notice kind="error">{escalationError}</Notice>}
            <div className={s.escalationActions}>
              <button type="button" className={s.ghost} disabled={escalating} onClick={() => setEscalationOpen(false)}>Cancel</button>
              <button type="submit" className={s.primary} disabled={escalating || !escalationReason.trim()}>
                {escalating ? "Sending…" : "Send request"}
              </button>
            </div>
          </form>
        </div>
      )}
    </section>
  );
}
