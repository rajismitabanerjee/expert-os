"use client";
/**
 * Wraps the teammate's components (feat/automation-ui) without editing them.
 * Their look is themed from workspace.module.css (.toneSlot, .eliSlot, .alertSlot).
 */
import type { ReactNode } from "react";
import { Info } from "lucide-react";
import ToneSlider from "./ToneSlider";
import ELI5Tooltip from "./ELI5Tooltip";
import AlertBanner from "./AlertBanner";
import type { Tone } from "./types";
import s from "../../app/workspace/workspace.module.css";

/** Same order as the labels inside ToneSlider. */
export const TONES = ["Polite", "Professional", "Firm", "Aggressive"] as const;

/**
 * Turn on ONLY if approving really notifies a manager. AlertBanner states
 * that a message was sent; it does not send anything itself.
 */
export const NOTIFY_ON_APPROVAL = false;

/** ToneSlider has no props, so we listen to its input's change event as it bubbles. */
export function ToneControl({ onChange, disabled }: { onChange: (t: Tone) => void; disabled?: boolean }) {
  return (
    <fieldset className={s.toneSlot} disabled={disabled}
      onChange={(e) => onChange(Number((e.target as unknown as HTMLInputElement).value) as Tone)}>
      <ToneSlider />
    </fieldset>
  );
}

export function Explain({ text, definition }: { text: string; definition: string }) {
  return <span className={s.eliSlot}><ELI5Tooltip text={text} definition={definition} /></span>;
}

export function ApprovalAlert({ show, onClose }: { show: boolean; onClose: () => void }) {
  return <div className={s.alertSlot}><AlertBanner show={show} onClose={onClose} /></div>;
}

export function Notice({ children, kind = "info" }: { children: ReactNode; kind?: "info" | "error" }) {
  return <div role={kind === "error" ? "alert" : "note"} className={`${s.notice} ${kind === "error" ? s.noticeError : ""}`}><Info size={15} /><span>{children}</span></div>;
}
