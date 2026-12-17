import Link from "next/link";
import type { ComponentProps, CSSProperties, ReactNode } from "react";

/* ---------- Status colours: one fixed mapping used everywhere ---------- */

type Tone = "green" | "amber" | "pink" | "blue" | "violet" | "neutral";

const TONES: Record<Tone, string> = {
  green: "border-green/35 bg-green/8 text-green",
  amber: "border-amber/35 bg-amber/8 text-amber",
  pink: "border-pink/35 bg-pink/8 text-pink",
  blue: "border-blue/35 bg-blue/8 text-blue",
  violet: "border-violet/35 bg-violet/8 text-violet",
  neutral: "border-border bg-surface-soft text-text-3",
};

const STATUS_TONE: Record<string, Tone> = {
  RUNNING: "blue",
  OPEN: "blue",
  COLLECTING: "blue",
  AGGREGATING: "blue",
  IN_PROGRESS: "blue",
  COMPLETED: "green",
  DONE: "green",
  PASSED: "green",
  ACCEPTED: "green",
  UPDATE_ACCEPTED: "green",
  REGISTERED: "green",
  COMPATIBLE: "green",
  PENDING: "amber",
  WAITING: "amber",
  TRAINING: "amber",
  SELECTED: "amber",
  APPROVED: "amber",
  FAILED: "pink",
  REJECTED: "pink",
  INCOMPATIBLE: "pink",
  DROPPED: "pink",
  DROPOUT: "pink",
  DISABLED: "pink",
  ABORTED: "pink",
};

export function toneOf(value: string): Tone {
  return STATUS_TONE[value.toUpperCase().replaceAll(" ", "_")] ?? "neutral";
}

/** A small pill: coloured border at 35% and fill at 8% of its colour. */
export function Chip({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ value }: { value: string | null | undefined }) {
  if (!value) return <span className="text-text-3">-</span>;
  return <Chip tone={toneOf(value)}>{value.replaceAll("_", " ").toLowerCase()}</Chip>;
}

/** The old name, kept so existing pages keep working. */
export const Badge = StatusBadge;

/* ---------- Headings ---------- */

/** Eyebrow, title and a line that says what the page is for. Admin pages use the compact size. */
export function PageHeader({
  title,
  eyebrow,
  description,
  variant = "admin",
  children,
}: {
  title: string;
  eyebrow?: string;
  description?: string;
  /** "public" is the full-size page title; "admin" is a step smaller. */
  variant?: "public" | "admin";
  children?: ReactNode;
}) {
  const pub = variant === "public";
  return (
    <header className="flex cursor-default select-none flex-wrap items-end justify-between gap-4">
      <div className={pub ? "space-y-3" : "space-y-1.5"}>
        {eyebrow && <p className="t-eyebrow">{eyebrow}</p>}
        <h1 className={pub ? "t-h1" : "t-h1-admin"}>{title}</h1>
        {description && (
          <p className={`max-w-[65ch] text-text-2 ${pub ? "text-base" : "text-[15px]"}`}>{description}</p>
        )}
      </div>
      {children}
    </header>
  );
}

/** Eyebrow + title + optional description, for a section of a public page. */
export function SectionHeader({
  eyebrow,
  title,
  description,
}: {
  eyebrow?: string;
  title: ReactNode;
  description?: ReactNode;
}) {
  return (
    <div>
      {eyebrow && <p className="t-eyebrow">{eyebrow}</p>}
      <h2 className="t-h2 mt-3 max-w-[24ch]">{title}</h2>
      {description && <p className="mt-4 max-w-[65ch] text-[15px] text-text-2">{description}</p>}
    </div>
  );
}

/* ---------- Surfaces ---------- */

export function Card({
  children,
  className = "",
  style,
}: {
  children: ReactNode;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div className={`rounded-[24px] border border-border bg-surface p-5 sm:p-6 ${className}`} style={style}>
      {children}
    </div>
  );
}

/** A large card: the login card, a framed iframe, a main block of a page. */
export function Panel({
  children,
  className = "",
  glass,
}: {
  children: ReactNode;
  className?: string;
  glass?: boolean;
}) {
  return (
    <div
      className={`rounded-[28px] border border-border p-6 sm:p-8 ${glass ? "card-glass" : "bg-surface"} ${className}`}
    >
      {children}
    </div>
  );
}

/** One number or word with a label: for the row of facts at the top of a page. */
export function Stat({
  label,
  children,
  hint,
}: {
  label: string;
  children: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <div className="rounded-[24px] border border-border bg-surface p-4 sm:p-5">
      <div className="text-xs font-semibold uppercase tracking-[0.14em] text-text-3">{label}</div>
      <div className="mt-1.5 font-display text-2xl font-semibold tabular-nums">{children}</div>
      {hint && <div className="mt-1 text-[13px] text-text-3">{hint}</div>}
    </div>
  );
}

export const StatCard = Stat;

export function Stats({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{children}</div>;
}

/** One coordinator linked to three clients. */
export function Logo() {
  const clients = [
    { x: 6, color: "var(--pink)" },
    { x: 16, color: "var(--amber)" },
    { x: 26, color: "var(--accent-2)" },
  ];
  return (
    <svg viewBox="0 0 32 32" aria-hidden className="h-8 w-8 shrink-0">
      {clients.map((c) => (
        <line key={c.x} x1={16} y1={8} x2={c.x} y2={25} stroke="var(--text-3)" strokeWidth={2} />
      ))}
      <circle cx={16} cy={7} r={5} fill="var(--green)" />
      {clients.map((c) => (
        <circle key={c.x} cx={c.x} cy={25} r={4} fill={c.color} />
      ))}
    </svg>
  );
}

export function GitHubIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" aria-hidden className={className} fill="currentColor">
      <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
    </svg>
  );
}

/* ---------- Buttons ---------- */

type ButtonVariant = "primary" | "secondary" | "light" | "icon" | "danger";

const BUTTON_BASE =
  "inline-flex items-center justify-center gap-2 rounded-full font-semibold transition disabled:cursor-not-allowed disabled:opacity-50";
const BUTTON_VARIANT: Record<ButtonVariant, string> = {
  primary: "bg-[image:var(--gradient-brand)] text-white hover:brightness-110 min-h-11 px-6 py-2.5 text-[15px]",
  secondary: "border border-border-strong text-text hover:bg-white/[0.06] min-h-11 px-5 py-2.5 text-[15px]",
  light: "bg-text text-on-accent hover:bg-white min-h-11 px-[18px] py-2.5 text-sm font-medium",
  icon: "h-11 w-11 border border-border-strong text-text hover:bg-white/[0.06]",
  danger: "border border-pink/50 text-pink hover:bg-pink/10 min-h-11 px-5 py-2.5 text-[15px]",
};

/** The class list of a button, for links and buttons that need the same look. */
export function buttonClass(variant: ButtonVariant = "primary", loading = false) {
  return `${BUTTON_BASE} ${BUTTON_VARIANT[variant]} ${loading ? "cursor-progress opacity-70" : ""}`;
}

export function Button({
  variant = "primary",
  loading,
  className = "",
  children,
  ...rest
}: { variant?: ButtonVariant; loading?: boolean } & ComponentProps<"button">) {
  return (
    <button
      type="button"
      {...rest}
      disabled={rest.disabled || loading}
      aria-busy={loading || undefined}
      className={`${buttonClass(variant, loading)} ${className}`}
    >
      {children}
    </button>
  );
}

export function ButtonLink({
  href,
  children,
  variant = "primary",
}: {
  href: string;
  children: ReactNode;
  variant?: Exclude<ButtonVariant, "icon">;
}) {
  return (
    <Link href={href} className={buttonClass(variant)}>
      {children}
    </Link>
  );
}

/* ---------- Form fields: like the login inputs ---------- */

export const fieldClass =
  "min-h-12 w-full rounded-[14px] border border-border-strong bg-surface-input px-4 text-text placeholder:text-text-3";

export function Input({ className = "", ...rest }: ComponentProps<"input">) {
  return <input {...rest} className={`${fieldClass} ${className}`} />;
}

export function Select({ className = "", ...rest }: ComponentProps<"select">) {
  return <select {...rest} className={`${fieldClass} ${className}`} />;
}

export function Textarea({ className = "", ...rest }: ComponentProps<"textarea">) {
  return <textarea {...rest} className={`${fieldClass} py-3 ${className}`} />;
}

/** A label above a field, in 14px/500. */
export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5 text-sm font-medium">
      <span>{label}</span>
      {children}
    </label>
  );
}

/* ---------- Pills: the look of the header nav ---------- */

export function pillClass(active: boolean) {
  return `inline-flex min-h-11 items-center gap-2 whitespace-nowrap rounded-full px-4 py-2 text-sm font-medium transition-colors ${
    active ? "bg-accent text-on-accent" : "text-text-3 hover:bg-white/[0.06] hover:text-text"
  }`;
}

export function Pills({ label, children }: { label?: string; children: ReactNode }) {
  return (
    <div aria-label={label} className="flex flex-wrap items-center gap-1.5">
      {children}
    </div>
  );
}

/* ---------- Table ---------- */

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-border">
      <table className="w-full text-left text-sm tabular-nums">
        <thead className="bg-surface-soft">
          <tr className="border-b border-row text-xs uppercase tracking-[0.08em] text-text-3">
            {head.map((h) => (
              <th key={h} className="whitespace-nowrap px-4 py-[11px] font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="bg-surface">{children}</tbody>
      </table>
    </div>
  );
}

export const Row = ({ children }: { children: ReactNode }) => (
  <tr className="border-b border-row align-top last:border-0 hover:bg-white/[0.04]">{children}</tr>
);
export const Cell = ({ children, mono }: { children: ReactNode; mono?: boolean }) => (
  <td className={`px-4 py-[11px] ${mono ? "break-all font-mono text-xs text-text-3" : ""}`}>{children}</td>
);

/** The "± std" part of a table value. */
export const Std = ({ children }: { children: ReactNode }) => (
  <span className="text-xs text-text-3">{children}</span>
);

export function Empty({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-2xl border border-dashed border-border-strong p-8 text-center text-sm text-text-3">
      {children}
    </p>
  );
}

export function Section({
  title,
  hint,
  children,
}: {
  title: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section className="space-y-3">
      <div>
        <h2 className="t-h3">{title}</h2>
        {hint && <p className="text-sm text-text-3">{hint}</p>}
      </div>
      {children}
    </section>
  );
}

export function Facts({ items }: { items: [string, ReactNode][] }) {
  return (
    <dl className="grid gap-x-8 gap-y-2.5 rounded-2xl border border-border bg-surface p-4 text-sm sm:grid-cols-[max-content_1fr]">
      {items.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="text-text-3">{k}</dt>
          <dd className="break-all">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Log console and JSON blocks. */
export function CodeBlock({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <pre
      className={`overflow-auto rounded-2xl border border-border bg-bg p-4 font-mono text-xs leading-relaxed text-text-2 ${className}`}
    >
      {children}
    </pre>
  );
}
