import type { ReactNode } from "react";

/** Eyebrow label above a section title. */
export function SectionTitle({ eyebrow, children }: { eyebrow: string; children: ReactNode }) {
  return (
    <div className="reveal pt-10">
      <p className="t-eyebrow">{eyebrow}</p>
      <h2 className="section-h2 mt-3 max-w-[22ch] font-display font-bold">{children}</h2>
    </div>
  );
}
