"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, Check, FileText, FolderOpen, Trash2, Upload } from "lucide-react";
import type { Domain } from "./types";
import { SAMPLES } from "./data";
import { Notice } from "./slots";
import s from "../../app/workspace/workspace.module.css";

const ACCEPT = [".pdf"];
const MAX_BYTES = 10 * 1024 * 1024;
const size = (n: number) => (n < 1048576 ? `${Math.max(1, Math.round(n / 1024))} KB` : `${(n / 1048576).toFixed(1)} MB`);

function DropZone({ title, hint, icon, file, onFile, onReady }: {
  title: string; hint: string; icon: React.ReactNode; file: File | null;
  onFile: (f: File | null) => void; onReady: (ready: boolean) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");

  /* Real progress: reads the file locally. */
  useEffect(() => {
    setProgress(0); onReady(false);
    if (!file) return;
    const reader = new FileReader();
    reader.onprogress = (e) => e.lengthComputable && setProgress((e.loaded / e.total) * 100);
    reader.onload = () => { setProgress(100); onReady(true); };
    reader.onerror = () => { setError("This file could not be read."); onFile(null); };
    reader.readAsArrayBuffer(file);
    return () => { reader.onload = null; reader.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [file]);

  const take = (f?: File) => {
    if (!f) return;
    if (!ACCEPT.some((x) => f.name.toLowerCase().endsWith(x))) {
      onFile(null);
      return setError("Use a PDF file.");
    }
    if (f.size > MAX_BYTES) {
      onFile(null);
      return setError("File exceeds the 10 MB limit. Choose a smaller PDF.");
    }
    setError(""); onFile(f);
  };

  return (
    <div className={`${s.drop} ${over ? s.dropOver : ""} ${file ? s.dropFull : ""}`}
      onDragOver={(e) => { e.preventDefault(); setOver(true); }}
      onDragLeave={(e) => !e.currentTarget.contains(e.relatedTarget as Node) && setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); take(e.dataTransfer.files[0]); }}>
      <input ref={input} type="file" hidden accept={ACCEPT.join(",")} onChange={(e) => { take(e.target.files?.[0]); e.target.value = ""; }} />
      <div className={s.dropIcon}>{icon}</div>
      <h3>{title}</h3>
      <p>{hint}</p>
      {file ? (
        <div className={s.fileRow}>
          <FileText size={18} />
          <div>
            <b>{file.name}</b>
            <small>{size(file.size)} · {progress < 100 ? `Reading ${Math.round(progress)}%` : "Ready to upload"}</small>
            <span className={s.bar}><i style={{ width: `${progress}%` }} /></span>
          </div>
          {progress === 100 && <Check size={17} className={s.okIcon} />}
          <button type="button" className={s.iconBtn} aria-label={`Remove ${file.name}`} onClick={() => onFile(null)}><Trash2 size={15} /></button>
        </div>
      ) : (
        <button type="button" className={s.ghost} onClick={() => input.current?.click()}><Upload size={15} /> Choose file or drop it here</button>
      )}
      <div className={s.types}><span>PDF</span><em>up to 10 MB per file</em></div>
      {error && <Notice kind="error">{error}</Notice>}
    </div>
  );
}

export default function UploadView({ domain, error, rulebook, caseFile, onRulebookChange, onCaseFileChange, onStart, onSample }: {
  domain: Domain; error: string; rulebook: File | null; caseFile: File | null;
  onRulebookChange: (file: File | null) => void; onCaseFileChange: (file: File | null) => void;
  onStart: (rulebook: File, caseFile: File) => void; onSample: () => void;
}) {
  const [a, setA] = useState(false);
  const [b, setB] = useState(false);
  const ready = a && b && rulebook && caseFile;
  return (
    <section className={s.upload}>
      <div className={s.uploadInner}>
        <span className={s.eyebrow}>New {SAMPLES[domain].label.toLowerCase()} case</span>
        <h1>Bring the rules and the facts.<br /><em>You make the call.</em></h1>
        <p className={s.lede}>ExpertOS reads both documents, prepares a cited draft and flags weak points. Nothing is exported until you approve it.</p>
        {error && <Notice kind="error">{error} Your files can be submitted again.</Notice>}
        <div className={s.drops}>
          <DropZone title="Rulebook" hint="Policy, regulation or contract that governs the case" icon={<BookOpen size={22} />} file={rulebook} onFile={onRulebookChange} onReady={setA} />
          <DropZone title="Case file" hint="Notice, claim, report or correspondence to respond to" icon={<FolderOpen size={22} />} file={caseFile} onFile={onCaseFileChange} onReady={setB} />
        </div>
        <div className={s.uploadActions}>
          <button type="button" className={s.primary} disabled={!ready} onClick={() => ready && onStart(rulebook, caseFile)}>Analyze case <ArrowRight size={16} /></button>
          <button type="button" className={s.link} onClick={onSample}>Open the sample {SAMPLES[domain].label.toLowerCase()} case</button>
        </div>
      </div>
    </section>
  );
}
