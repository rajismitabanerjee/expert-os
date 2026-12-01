"use client";
import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, FileText, Minus, Plus, RefreshCw } from "lucide-react";
import type { CaseSession } from "./types";
import { SAMPLES } from "./data";
import { Explain, Notice } from "./slots";
import s from "../../app/workspace/workspace.module.css";

type TextRange = { start: number; end: number };

function findExactCitationRanges(text: string, citations: { text: string }[]): TextRange[] {
  const source = text.toLowerCase();
  const ranges: TextRange[] = [];

  for (const citation of citations) {
    const quote = citation.text.trim();
    if (!quote) continue;
    const query = quote.toLowerCase();
    let from = 0;
    let start = source.indexOf(query, from);
    while (start !== -1) {
      ranges.push({ start, end: start + query.length });
      from = start + query.length;
      start = source.indexOf(query, from);
    }
  }

  return ranges;
}

function renderCitationText(text: string, offset: number, ranges: TextRange[], key: string) {
  const boundaries = new Set([0, text.length]);
  for (const range of ranges) {
    if (range.start > offset && range.start < offset + text.length) boundaries.add(range.start - offset);
    if (range.end > offset && range.end < offset + text.length) boundaries.add(range.end - offset);
  }

  const points = [...boundaries].sort((a, b) => a - b);
  return points.slice(0, -1).map((start, index) => {
    const end = points[index + 1];
    const value = text.slice(start, end);
    const absoluteStart = offset + start;
    const highlighted = ranges.some((range) => range.start <= absoluteStart && range.end >= offset + end);
    return highlighted
      ? <mark key={`${key}-${index}`} className={s.citationHighlight}>{value}</mark>
      : <span key={`${key}-${index}`}>{value}</span>;
  });
}

export default function DocumentPanel({ session, target, onReplace, showReplace = true }: {
  session: CaseSession; target: { page: number; n: number } | null; onReplace?: () => void; showReplace?: boolean;
}) {
  const sample = SAMPLES[session.result.domain];
  const first = 1;
  const contentFirst = session.isSample ? sample.startPage : 1;
  const last = session.isSample
    ? sample.pageCount ?? contentFirst + sample.pages.length - 1
    : session.file?.pageCount ?? Infinity;
  const [page, setPage] = useState(first);
  const [zoom, setZoom] = useState(100);
  const scroller = useRef<HTMLDivElement>(null);
  const go = (p: number) => setPage(Math.min(last, Math.max(first, p || first)));

  useEffect(() => { if (target) { go(target.page); scroller.current?.scrollTo({ top: 0 }); } 
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [target]);

  const content = session.isSample ? sample.pages[page - contentFirst] : null;
  const cited = session.result.citations.filter((c) => c.page === page);
  const file = session.file;
  const name = file?.name ?? sample.file;

  return (
    <section className={s.docPanel} aria-label="The case">
      <header className={s.panelHead}>
        <div className={s.docName}><FileText size={18} /><div><h2>{name}</h2><small>{name.split(".").pop()?.toUpperCase()} · The case{session.isSample && " · Sample"}</small></div></div>
        {showReplace && onReplace && <button type="button" className={s.ghost} onClick={onReplace}><RefreshCw size={14} /> Replace</button>}
      </header>
      <div className={s.toolbar}>
        <div>
          <button type="button" className={s.iconBtn} aria-label="Previous page" disabled={page <= first} onClick={() => go(page - 1)}><ChevronLeft size={16} /></button>
          <label>Page <input type="number" min={first} max={Number.isFinite(last) ? last : undefined} value={page} aria-label="Page number" onChange={(e) => go(Number(e.target.value))} />{Number.isFinite(last) && <span>of {last}</span>}</label>
          <button type="button" className={s.iconBtn} aria-label="Next page" disabled={page >= last} onClick={() => go(page + 1)}><ChevronRight size={16} /></button>
        </div>
        <div>
          <button type="button" className={s.iconBtn} aria-label="Zoom out" disabled={zoom <= 70} onClick={() => setZoom(zoom - 10)}><Minus size={15} /></button>
          <button type="button" className={s.zoom} title="Reset zoom" onClick={() => setZoom(100)}>{zoom}%</button>
          <button type="button" className={s.iconBtn} aria-label="Zoom in" disabled={zoom >= 160} onClick={() => setZoom(zoom + 10)}><Plus size={15} /></button>
        </div>
      </div>
      <div className={s.docScroll} ref={scroller}>
        {session.isSample && !content ? (
          <Notice>Sample content for page {page} is not available. This sample includes content for pages {contentFirst}-{contentFirst + sample.pages.length - 1}.</Notice>
        ) : content ? (
          <article key={page} className={s.paper} style={{ zoom: zoom / 100 }}>
            <div className={s.letterhead}><b>{session.result.domain === "tax" ? "Revenue Office" : session.result.domain === "tech" ? "Meridian Cloud" : "Northbridge Health"}</b><span>Ref. {session.reference}</span></div>
            <h3>{content.heading}</h3>
            {content.paragraphs.map((paragraph, i) => {
              const paragraphText = paragraph.map((part) => part.text).join("");
              const ranges = findExactCitationRanges(paragraphText, cited);
              let offset = 0;
              return (
                <p key={i}>{paragraph.map((part, j) => {
                  const start = offset;
                  offset += part.text.length;
                  if (part.eli5) {
                    const exactMatch = ranges.some((range) => range.start <= start && range.end >= offset);
                    const explanation = <Explain text={part.text} definition={part.eli5} />;
                    return exactMatch
                      ? <mark key={`${page}-${j}`} className={s.citationHighlight}>{explanation}</mark>
                      : <span key={`${page}-${j}`}>{explanation}</span>;
                  }
                  return <span key={`${page}-${j}`}>{renderCitationText(part.text, start, ranges, `${page}-${j}`)}</span>;
                })}</p>
              );
            })}
            <footer>Page {page}</footer>
          </article>
        ) : file?.isPdf ? (
          <iframe key={`${page}-${zoom}`} className={s.frame} title={name} src={`${file.url}#page=${page}&zoom=${zoom}`} />
        ) : file ? (
          <Notice>Inline preview is available for PDF files. <a href={file.url} download={file.name}>Download this file</a> to read it.</Notice>
        ) : null}
      </div>
      <div className={s.context}>
        <span className={s.eyebrow}>Cited on page {page}</span>
        {cited.length ? cited.map((c) => <blockquote key={c.text}>{c.text}</blockquote>) : <p>No citations on this page.</p>}
        {!session.isSample && file?.isPdf && cited.length > 0 && (
          <Notice>Uploaded PDF citations are listed by page, but cannot be highlighted because source-position data is unavailable.</Notice>
        )}
        {content && <small>Select a highlighted phrase for a plain-language explanation.</small>}
      </div>
    </section>
  );
}
