"use client";

import { useState } from "react";
import { Copy, Share2 } from "lucide-react";
import s from "../../app/page.module.css";

export default function ShareExpertOS() {
  const [message, setMessage] = useState("");

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setMessage("Link copied.");
    } catch {
      setMessage("Could not copy the link in this browser.");
    }
  };

  const share = async () => {
    if (!navigator.share) {
      await copyLink();
      return;
    }

    try {
      await navigator.share({
        title: "ExpertOS",
        text: "Explore ExpertOS, an evidence-led review workspace.",
        url: window.location.href,
      });
      setMessage("Share options opened.");
    } catch (reason) {
      if (reason instanceof DOMException && reason.name === "AbortError") return;
      setMessage("Could not open sharing. Copy the link instead.");
    }
  };

  return (
    <div className={s.shareControl} role="group" aria-label="Share ExpertOS">
      <button type="button" onClick={() => { void share(); }}><Share2 size={14} /> Share ExpertOS</button>
      <button type="button" onClick={() => { void copyLink(); }}><Copy size={14} /> Copy link</button>
      <span className={s.shareMessage} role="status">{message}</span>
    </div>
  );
}
