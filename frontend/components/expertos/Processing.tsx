"use client";
import { Check } from "lucide-react";
import type { ProcessingStatus } from "./types";
import s from "../../app/workspace/workspace.module.css";

const STAGES = [
  ["Uploading documents", "Sending both PDFs to ExpertOS"],
  ["Starting analysis", "Waiting for the backend to accept the job"],
  ["Queued for analysis", "Waiting for an available worker"],
  ["Analyzing documents", "The backend is processing your case"],
];

const STAGE_INDEX: Record<ProcessingStatus, number> = {
  uploading: 0,
  submitting: 1,
  queued: 2,
  processing: 3,
};

export default function Processing({ status, onCancel }: { status: ProcessingStatus; onCancel: () => void }) {
  const step = STAGE_INDEX[status];
  return (
    <section className={s.processing} aria-live="polite">
      <div className={s.scanSheet} aria-hidden="true">{Array.from({ length: 11 }, (_, i) => <i key={i} />)}<b /></div>
      <div>
        <h2>Working through your case</h2>
        <ol className={s.stages}>
          {STAGES.map(([title, sub], i) => (
            <li key={title} className={i < step ? s.done : i === step ? s.active : ""}>
              <span>{i < step ? <Check size={14} /> : i + 1}</span>
              <div><b>{title}</b><small>{sub}</small></div>
            </li>
          ))}
        </ol>
        <button type="button" className={s.link} onClick={onCancel}>Cancel</button>
      </div>
    </section>
  );
}
