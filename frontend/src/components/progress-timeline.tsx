"use client";

import { useState, type CSSProperties } from "react";

type Week = { week: string; date: string; items: string[] };


/** The weekly notes as an accordion, oldest week first. Takes them newest first, as site.ts keeps
 * them. The latest week is open and marked; the others start closed. */
export function ProgressTimeline({ updates }: { updates: Week[] }) {
  const weeks = [...updates].reverse();
  const last = weeks.length - 1;
  const [open, setOpen] = useState<number[]>([last]);

  const toggle = (i: number) =>
    setOpen((now) => (now.includes(i) ? now.filter((n) => n !== i) : [...now, i]));

  return (
    <ol className="space-y-2.5">
      {weeks.map((w, i) => {
        const isOpen = open.includes(i);
        const latest = i === last;
        return (
          <li
            key={w.week}
            className={`rounded-2xl border ${
              latest ? "border-accent/45 bg-accent/8" : "border-border bg-surface"
            }`}
          >
            <h3>
              <button
                type="button"
                aria-expanded={isOpen}
                aria-controls={`week-${i}`}
                onClick={() => toggle(i)}
                className={`flex min-h-12 w-full items-center gap-3 rounded-2xl px-5 py-4 text-left`}
              >
                <span className="font-semibold text-text">{w.week}</span>
                {latest && (
                  <span className="rounded-full bg-accent px-2.5 py-0.5 text-xs font-semibold text-on-accent">Latest</span>
                )}
                <span className={`ml-auto text-sm ${latest ? "text-link" : "text-text-3"}`}>{w.date}</span>
                <svg
                  viewBox="0 0 16 16"
                  aria-hidden
                  className={`h-4 w-4 shrink-0 text-text-3 transition-transform duration-200 motion-reduce:transition-none ${isOpen ? "rotate-90" : ""}`}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={2}
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M6 3l5 5-5 5" />
                </svg>
              </button>
            </h3>
            <div id={`week-${i}`} className="timeline-panel" data-open={isOpen || undefined} inert={!isOpen}>
              <ul className="min-h-0 list-disc space-y-1.5 overflow-hidden pr-5 pb-0 pl-10 text-[15px] text-text-2">
                {w.items.map((item, n) => (
                  <li key={item} className="timeline-bullet" style={{ "--n": n } as CSSProperties}>
                    {item}
                  </li>
                ))}
                <li aria-hidden className="h-3 list-none" />
              </ul>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
