import { HeroNetwork } from "@/components/hero-network";
import { RevealOnScroll } from "@/components/reveal-on-scroll";
import { SectionTitle } from "@/components/section-title";
import type { CSSProperties, ReactNode } from "react";
import { ProgressTimeline } from "@/components/progress-timeline";
import { TypedText } from "@/components/typed-text";
import Link from "next/link";
import { updates } from "@/content/site";
import results from "@/content/results.json";

const features = [
  {
    color: "blue",
    title: "Compatibility",
    text: "A conformance check catches clients whose feature order, units, encodings or labels differ, before they join a run.",
    icon: (
      <>
        <circle cx="12" cy="12" r="9" />
        <path d="M8.5 12.5l2.5 2.5 4.5-5" />
      </>
    ),
  },
  {
    color: "amber",
    title: "Robustness",
    text: "Slow clients, dropouts, duplicate or stale updates, and coordinator crashes that resume from stored state instead of round zero.",
    icon: <path d="M12 3l7.5 3v5.5c0 4.6-3.1 8.2-7.5 9.5-4.4-1.3-7.5-4.9-7.5-9.5V6L12 3z" />,
  },
  {
    color: "green",
    title: "Observability",
    text: "Event logs, latency tracking and a reproducible report at the end of every run.",
    icon: <path d="M3 12h4l2.5-6 4 12 2.5-6H21" />,
  },
];

const steps = [
  ["01", "pink", "Open", "The coordinator opens a round and each client downloads the current global model through the gateway."],
  ["02", "amber", "Train", "Each client trains on its own data. The data never leaves its machine."],
  ["03", "blue", "Report", "Clients upload only their model updates through the gateway, which stores them."],
  ["04", "green", "Combine", "The coordinator reads the stored updates and combines them into a new global model."],
];


const display = "font-display";

// The four cards under the hero. `color` names a status/data colour token.
const stats = [
  {
    color: "green",
    label: "PRIVACY",
    number: "0",
    title: "raw records leave a client",
    chips: ["Only model updates travel"],
    icon: (
      <>
        <rect x="4" y="11" width="16" height="10" rx="2" />
        <path d="M8 11V7a4 4 0 0 1 8 0v4" />
      </>
    ),
  },
  {
    color: "violet",
    label: "STRATEGIES",
    number: "5",
    title: "aggregation strategies",
    chips: ["FedAvg", "FedProx", "FedAdam", "FedNova", "FedMedian"],
    icon: (
      <>
        <circle cx="12" cy="5" r="2.2" />
        <circle cx="5" cy="19" r="2.2" />
        <circle cx="19" cy="19" r="2.2" />
        <path d="M12 7.2v4.3M12 11.5l-5.6 5.6M12 11.5l5.6 5.6" />
      </>
    ),
  },
  {
    color: "blue",
    label: "DATA SETS",
    number: "2",
    title: "real-world data sets",
    chips: ["Bank Marketing · tabular", "SMS Spam · text"],
    icon: (
      <>
        <ellipse cx="12" cy="5.5" rx="7" ry="2.8" />
        <path d="M5 5.5v13c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8v-13M5 12c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8" />
      </>
    ),
  },
  {
    color: "amber",
    label: "ROBUSTNESS",
    number: "7",
    title: "failure scenarios the system survives",
    chips: ["Dropout", "Crash", "Late update", "+4 more"],
    icon: <path d="M12 3l7.5 3v5.5c0 4.6-3.1 8.2-7.5 9.5-4.4-1.3-7.5-4.9-7.5-9.5V6L12 3z" />,
  },
];

const f1 = (key: string) => results.tabular[key as keyof typeof results.tabular].f1[0].toFixed(3);

const basics = [
  {
    n: "01",
    color: "pink",
    title: "Pool everything",
    text: "Every bank sends its customer records to one server. Good for training, but private data now sits in one place and crosses company lines.",
    f1: f1("centralized"),
    note: "pooled data",
    icon: (
      <>
        <ellipse cx="12" cy="7" rx="6" ry="2.6" />
        <path d="M6 7v6c0 1.4 2.7 2.6 6 2.6s6-1.2 6-2.6V7" />
        <path d="M12 21v-3.5M9.5 19.2L12 21.5l2.5-2.3" />
      </>
    ),
  },
  {
    n: "02",
    color: "amber",
    title: "Train alone",
    text: "Each bank trains only on its own records. The data stays private, but every model learns from a small slice of the picture.",
    f1: f1("local_only"),
    note: "local only",
    icon: <circle cx="12" cy="12" r="4.5" />,
  },
  {
    n: "03",
    color: "violet",
    title: "Train together, share nothing raw",
    text: "Each bank trains the shared model on its own machine and sends back only what the model learned. The coordinator combines those lessons into a better model.",
    f1: f1("fedavg_iid"),
    note: "federated",
    highlight: true,
    icon: (
      <>
        <circle cx="12" cy="5" r="2.2" />
        <circle cx="5" cy="19" r="2.2" />
        <circle cx="19" cy="19" r="2.2" />
        <path d="M12 7.2v4.3M12 11.5l-5.6 5.6M12 11.5l5.6 5.6" />
      </>
    ),
  },
];

const paths = [
  {
    href: "/demo",
    line: "For everyone · 3 min",
    title: "Watch a round play out",
    text: "An animated replay of a real run, plus seven things that can go wrong.",
  },
  {
    href: "/results",
    line: "For reviewers",
    title: "See what we measured",
    text: "Five strategies, attacks and privacy modes, compared on two data sets.",
  },
  {
    href: "/docs",
    line: "For developers",
    title: "Run it yourself",
    text: "Setup, REST API, client integration and security notes.",
  },
];

/** The heading of a section: a small label and the h2. */
function SectionHeader({ label, children, h2Class = "" }: { label: string; children: ReactNode; h2Class?: string }) {
  return (
    <div className="reveal">
      <p className="text-[13px] font-semibold tracking-[0.14em] text-accent uppercase">{label}</p>
      <h2 className={`${display} section-h2 mt-3 font-semibold tracking-[-0.02em] ${h2Class}`}>{children}</h2>
    </div>
  );
}

/** One section of the home page. The sections follow each other in one continuous scroll. */
function Page({ children, hero = false }: { children: ReactNode; hero?: boolean }) {
  return (
    <section
      data-reveal-section
      className={hero ? "flex min-h-[calc(100dvh-7rem)] flex-col justify-center py-10" : "py-[60px]"}
    >
      {children}
    </section>
  );
}

export default function Home() {
  return (
    <RevealOnScroll>
      <Page hero>
        <div className="grid items-center gap-12 lg:grid-cols-[1.1fr_1fr]">
          <div className="hero-in min-w-0">
            <p className={`${display} text-[22px] font-bold tracking-[0.32em] text-text-2`}>WE ARE</p>
            <h1
              className={`${display} mt-1 font-bold text-text`}
              style={{ fontSize: "clamp(88px, 11vw, 190px)", lineHeight: 0.95, letterSpacing: "-0.045em" }}
            >
              Fed
              <span
                className="bg-clip-text text-transparent"
                style={{ backgroundImage: "var(--gradient-wordmark)" }}
              >
                Up
              </span>
            </h1>
            <TypedText
              className="mt-7 min-h-[160px] max-w-[65ch] text-[clamp(16px,1.1vw,19px)] leading-[1.6] text-text-3"
              parts={[
                { text: "Train one model together, without sharing the data. ", className: "text-text" },
                {
                  text: "A cross-silo federated learning framework: a central coordinator trains PyTorch models across independently operated clients, such as banks or telecom providers, without collecting their raw data.",
                },
              ]}
            />
            <div className="mt-9 flex flex-wrap gap-3">
              <Link
                href="/demo"
                className={`inline-flex min-h-12 items-center gap-3 rounded-full bg-[image:var(--gradient-brand)] py-2 pr-2 pl-6 font-semibold text-white `}
              >
                See how it works
                <span aria-hidden className="grid h-9 w-9 place-items-center rounded-full bg-white text-on-accent">
                  →
                </span>
              </Link>
              <Link
                href="/results"
                className={`inline-flex min-h-12 items-center rounded-full border border-border-strong px-6 py-3.5 font-semibold text-text hover:bg-white/[0.06] `}
              >
                View results
              </Link>
            </div>
          </div>

          <div className="hero-in hero-in-late min-w-0">
            <div className="mx-auto w-full max-w-[min(720px,45vw)] max-lg:max-w-[560px]">
              <HeroNetwork />
            </div>
          </div>
        </div>
      </Page>

      <Page>
        <SectionTitle eyebrow="At a glance">
          The project in four numbers.
        </SectionTitle>
        <div aria-label="Project at a glance" role="group" className="mt-8 grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4">
          {stats.map((c, i) => (
            <div
              key={c.label}
              style={{ "--i": i + 1 } as CSSProperties}
              className="reveal relative flex min-h-[200px] flex-col gap-2.5 overflow-hidden rounded-3xl border border-border bg-surface p-7"
            >
              <div
                aria-hidden
                className="pointer-events-none absolute -top-[50px] -right-[50px] h-[140px] w-[140px] rounded-full"
                style={{ backgroundImage: `radial-gradient(circle, color-mix(in srgb, var(--${c.color}) 10%, transparent), transparent 70%)` }}
              />
              <div className="relative flex items-center justify-between">
                <span className="text-xs font-semibold tracking-[0.14em]" style={{ color: `var(--${c.color})` }}>
                  {c.label}
                </span>
                <span
                  aria-hidden
                  className="grid h-9 w-9 place-items-center rounded-2xl"
                  style={{ background: `color-mix(in srgb, var(--${c.color}) 14%, transparent)`, color: `var(--${c.color})` }}
                >
                  <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
                    {c.icon}
                  </svg>
                </span>
              </div>
              <p
                className={`${display} relative bg-clip-text text-[52px] leading-none font-bold tracking-[-0.04em] text-transparent`}
                style={{ backgroundImage: `linear-gradient(180deg, var(--text) 30%, var(--${c.color}) 130%)` }}
              >
                {c.number}
              </p>
              <p className="relative text-base font-medium text-text">{c.title}</p>
              <ul className="relative mt-auto flex flex-wrap gap-1.5">
                {c.chips.map((chip) => (
                  <li
                    key={chip}
                    className="rounded-full border px-2.5 py-1 text-xs font-medium"
                    style={{ borderColor: `color-mix(in srgb, var(--${c.color}) 35%, transparent)`, background: `color-mix(in srgb, var(--${c.color}) 8%, transparent)`, color: `var(--${c.color})` }}
                  >
                    {chip}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </Page>

      <Page>
        <div>
          <SectionHeader label="New to federated learning?" h2Class="max-w-[760px]">
            Three ways to train on data that lives in different places.
          </SectionHeader>
          <div className="mt-10 grid grid-cols-[repeat(auto-fit,minmax(300px,1fr))] gap-5">
            {basics.map((c, i) => (
              <article
                key={c.title}
                className={`reveal flex flex-col gap-3 rounded-3xl border p-8 ${
                  c.highlight
                    ? "border-accent/45 bg-[linear-gradient(180deg,color-mix(in_srgb,var(--accent)_12%,transparent),color-mix(in_srgb,var(--accent)_2%,transparent))]"
                    : "border-border bg-surface-soft"
                }`}
                style={{ "--i": i + 1 } as CSSProperties}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <span className={`${display} text-sm font-semibold`} style={{ color: `var(--${c.color})` }}>
                      {c.n}
                    </span>
                    {c.highlight && (
                      <span className="rounded-full bg-accent px-2.5 py-0.5 text-xs font-semibold text-on-accent">
                        FedUp
                      </span>
                    )}
                  </div>
                  <span
                    aria-hidden
                    className="grid h-10 w-10 place-items-center rounded-2xl"
                    style={{ background: `color-mix(in srgb, var(--${c.color}) 12%, transparent)`, color: `var(--${c.color})` }}
                  >
                    <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
                      {c.icon}
                    </svg>
                  </span>
                </div>
                <h3 className={`${display} text-[22px] font-semibold`}>{c.title}</h3>
                <p className="mb-4 text-base text-text-2">{c.text}</p>
                <div className="mt-auto flex items-baseline justify-between border-t border-border pt-4">
                  <span className="text-[13px] text-text-3">
                    Bank Marketing F1 <span className="opacity-80">· {c.note}</span>
                  </span>
                  <span className={`${display} text-xl font-semibold tabular-nums`} style={{ color: `var(--${c.color})` }}>
                    {c.f1}
                  </span>
                </div>
              </article>
            ))}
          </div>
          <p className="mt-6 text-[15px] text-text-3">
            Scores: F1 on the Bank Marketing test set, IID clients. Details on the{" "}
            <Link href="/results" className={`rounded text-link hover:text-text`}>
              Results page →
            </Link>
          </p>
        </div>
      </Page>

      <Page>
        <div>
          <SectionHeader label="What this project adds">Three things a real deployment needs</SectionHeader>
          <div className="mt-10 grid grid-cols-[repeat(auto-fit,minmax(300px,1fr))] gap-5">
            {features.map((f, i) => (
              <div
                key={f.title}
                className="reveal rounded-3xl border border-border bg-surface p-8"
                style={{ "--i": i + 1 } as CSSProperties}
              >
                <span
                  aria-hidden
                  className="grid h-12 w-12 place-items-center rounded-[14px]"
                  style={{ background: `color-mix(in srgb, var(--${f.color}) 15%, transparent)`, color: `var(--${f.color})` }}
                >
                  <svg viewBox="0 0 24 24" className="h-[22px] w-[22px]" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
                    {f.icon}
                  </svg>
                </span>
                <h3 className={`${display} mt-5 text-[22px] font-semibold`}>{f.title}</h3>
                <p className="mt-2.5 text-text-2">{f.text}</p>
              </div>
            ))}
          </div>
        </div>
      </Page>

      <Page>
        <div
          className="rounded-[32px] border border-border p-6 sm:p-14"
          style={{ background: "radial-gradient(120% 140% at 100% 0%, color-mix(in srgb, var(--blue) 10%, transparent), var(--surface) 55%)" }}
        >
          <SectionHeader label="How a round works">
            Four steps, repeated every round.
            <br />
            The raw data never leaves a client.
          </SectionHeader>
          <ol className="mt-12 grid list-none grid-cols-[repeat(auto-fit,minmax(220px,1fr))] gap-6">
            {steps.map(([n, color, title, text], i) => (
              <li
                key={n}
                className="reveal border-t-2 pt-5"
                style={{ borderColor: `var(--${color})`, "--i": i + 1 } as CSSProperties}
              >
                <span className={`${display} text-sm font-semibold`} style={{ color: `var(--${color})` }}>
                  {n}
                </span>
                <h3 className={`${display} mt-1.5 text-[22px] font-semibold`}>{title}</h3>
                <p className="mt-2 text-[15px] text-text-2">{text}</p>
              </li>
            ))}
          </ol>
          <p className="mt-10 text-[15px] text-text-3">
            Two data sets are covered: tabular (Bank Marketing) and text (SMS Spam), in a local simulation mode and in
            a distributed mode over HTTPS.
          </p>
        </div>
      </Page>

      <Page>
        <div>
          <SectionHeader label="Where to go next">Pick your path</SectionHeader>
          <div className="mt-10 grid grid-cols-[repeat(auto-fit,minmax(260px,1fr))] gap-5">
            {paths.map((x, i) => (
              <Link
                key={x.href}
                href={x.href}
                className={`reveal group block rounded-3xl border border-border bg-surface p-7 transition-[transform,border-color] duration-200 hover:-translate-y-0.5 hover:border-accent/50 motion-reduce:transition-none motion-reduce:hover:translate-y-0 `}
                style={{ "--i": i + 1 } as CSSProperties}
              >
                <p className="text-[13px] text-text-3">{x.line}</p>
                <h3 className={`${display} mt-2 text-[22px] font-semibold`}>
                  {x.title}{" "}
                  <span aria-hidden className="inline-block transition-transform duration-200 group-hover:translate-x-1 motion-reduce:transition-none motion-reduce:group-hover:translate-x-0">
                    →
                  </span>
                </h3>
                <p className="mt-2 text-[15px] text-text-2">{x.text}</p>
              </Link>
            ))}
          </div>
        </div>
      </Page>

      <Page>
        <div className="flex flex-wrap gap-12">
          <div className="min-w-0 flex-[1_1_300px] lg:sticky lg:top-[120px] lg:self-start">
            <SectionHeader label="Progress log">What we built, week by week</SectionHeader>
            <p className="reveal mt-4 text-base text-text-3" style={{ "--i": 1 } as CSSProperties}>
              Open a week to see what changed.
            </p>
          </div>
          <div className="reveal min-w-0 flex-[2_1_560px]" style={{ "--i": 1 } as CSSProperties}>
            <ProgressTimeline updates={updates} />
          </div>
        </div>
      </Page>
    </RevealOnScroll>
  );
}
