import { HeroNetwork } from "@/components/hero-network";
import { SectionTitle } from "@/components/section-title";
import type { CSSProperties } from "react";
import { ProgressTimeline } from "@/components/progress-timeline";
import { TypedText } from "@/components/typed-text";
import Link from "next/link";
import { Card } from "@/components/ui";
import { updates } from "@/content/site";

const features = [
  {
    title: "Compatibility",
    tone: "border-t-danger text-danger",
    text: "A conformance check catches clients whose feature order, units, encodings or labels differ, before they join a run.",
  },
  {
    title: "Robustness",
    tone: "border-t-warning text-warning",
    text: "Slow clients, dropouts, duplicate or stale updates, and coordinator crashes that resume from stored state instead of round zero.",
  },
  {
    title: "Observability",
    tone: "border-t-accent text-accent",
    text: "Event logs, latency tracking and a reproducible report at the end of every run.",
  },
];

const steps = [
  ["1", "Open", "var(--danger)", "The coordinator opens a round and each client downloads the current global model through the gateway."],
  ["2", "Train", "var(--warning)", "Each client trains on its own data. The data never leaves its machine."],
  ["3", "Report", "var(--accent)", "Clients upload only their model updates through the gateway, which stores them."],
  ["4", "Combine", "var(--mint)", "The coordinator reads the stored updates and averages them into a new global model."],
];

const focus = "focus-visible:outline-2! focus-visible:outline-offset-2! focus-visible:outline-[#8B7CFF]!";

const display = "font-[family-name:var(--font-space-grotesk)]";

// The four cards under the hero. `color` is "r,g,b" so it can be used with any opacity.
const stats = [
  {
    color: "61,214,160",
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
    color: "139,124,255",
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
    color: "77,139,255",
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
    color: "245,184,77",
    label: "ROBUSTNESS",
    number: "7",
    title: "failure scenarios the system survives",
    chips: ["Dropout", "Crash", "Late update", "+4 more"],
    icon: <path d="M12 3l7.5 3v5.5c0 4.6-3.1 8.2-7.5 9.5-4.4-1.3-7.5-4.9-7.5-9.5V6L12 3z" />,
  },
];

export default function Home() {
  return (
    <>
      <div className="w-full">
        {/* The landing screen: text on the left, the animation on the right. */}
        <section className="grid items-center gap-12 pt-16 pb-20 sm:pt-24 lg:grid-cols-[1.1fr_1fr]">
          <div className="hero-in min-w-0">
            <p className={`${display} text-[22px] font-bold tracking-[0.32em] text-[#C8C8D4]`}>WE ARE</p>
            <h1
              className={`${display} mt-1 font-bold text-[#F2F2F2]`}
              style={{ fontSize: "clamp(88px, 11vw, 190px)", lineHeight: 0.95, letterSpacing: "-0.045em" }}
            >
              Fed
              <span
                className="bg-clip-text text-transparent"
                style={{ backgroundImage: "linear-gradient(90deg, #E8D96A 0%, #B9F5A2 40%, #7FD8C4 70%, #5A9BE6 100%)" }}
              >
                Up
              </span>
            </h1>
            <TypedText
              className="mt-7 min-h-[160px] max-w-[65ch] text-[clamp(16px,1.1vw,19px)] leading-[1.6] text-[#9A9AAE]"
              parts={[
                { text: "Train one model together, without sharing the data. ", className: "text-[#F2F2F7]" },
                {
                  text: "A cross-silo federated learning framework: a central coordinator trains PyTorch models across independently operated clients, such as banks or telecom providers, without collecting their raw data.",
                },
              ]}
            />
            <div className="mt-9 flex flex-wrap gap-3">
              <Link
                href="/demo"
                className={`inline-flex min-h-12 items-center gap-3 rounded-full bg-gradient-to-r from-[#8B7CFF] to-[#4D8BFF] py-2 pr-2 pl-6 font-semibold text-white focus-visible:rounded-full! ${focus}`}
              >
                See how it works
                <span aria-hidden className="grid h-9 w-9 place-items-center rounded-full bg-white text-[#0B0820]">
                  →
                </span>
              </Link>
              <Link
                href="/results"
                className={`inline-flex min-h-12 items-center rounded-full border border-white/[0.16] px-6 py-3.5 font-semibold text-[#F2F2F7] hover:bg-white/[0.06] focus-visible:rounded-full! ${focus}`}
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
        </section>

        <section aria-label="Project at a glance" className="grid grid-cols-[repeat(auto-fit,minmax(240px,1fr))] gap-4">
          {stats.map((c) => (
            <div
              key={c.label}
              className="relative flex min-h-[200px] flex-col gap-2.5 overflow-hidden rounded-3xl border border-white/[0.08] bg-[#0B0B16] p-7"
            >
              <div
                aria-hidden
                className="pointer-events-none absolute -top-[50px] -right-[50px] h-[140px] w-[140px] rounded-full"
                style={{ backgroundImage: `radial-gradient(circle, rgba(${c.color},0.10), transparent 70%)` }}
              />
              <div className="relative flex items-center justify-between">
                <span className="text-xs font-semibold tracking-[0.14em]" style={{ color: `rgb(${c.color})` }}>
                  {c.label}
                </span>
                <span
                  aria-hidden
                  className="grid h-9 w-9 place-items-center rounded-xl"
                  style={{ background: `rgba(${c.color},0.14)`, color: `rgb(${c.color})` }}
                >
                  <svg viewBox="0 0 24 24" className="h-[18px] w-[18px]" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
                    {c.icon}
                  </svg>
                </span>
              </div>
              <p
                className={`${display} relative bg-clip-text text-[52px] leading-none font-bold tracking-[-0.04em] text-transparent`}
                style={{ backgroundImage: `linear-gradient(180deg, #FFFFFF 30%, rgb(${c.color}) 130%)` }}
              >
                {c.number}
              </p>
              <p className="relative text-base font-medium text-[#F2F2F7]">{c.title}</p>
              <ul className="relative mt-auto flex flex-wrap gap-1.5">
                {c.chips.map((chip) => (
                  <li
                    key={chip}
                    className="rounded-full border px-2.5 py-1 text-xs font-medium"
                    style={{ borderColor: `rgba(${c.color},0.35)`, background: `rgba(${c.color},0.08)`, color: `rgb(${c.color})` }}
                  >
                    {chip}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      </div>

      <div id="explore" className="scroll-mt-16 space-y-28 pt-28 pb-8">
        <section className="space-y-8">
          <SectionTitle outline="About" eyebrow="What this project adds">
            Research code simulates federated learning on one machine. A real deployment needs more.
          </SectionTitle>
          <div className="grid gap-5 md:grid-cols-3">
            {features.map((f) => (
              <Card key={f.title} className={`lift-card border-t-2 p-6 ${f.tone}`}>
                <h3 className="text-lg font-semibold">{f.title}</h3>
                <p className="mt-3 text-muted">{f.text}</p>
              </Card>
            ))}
          </div>
        </section>

        <section className="space-y-10">
          <SectionTitle outline="Process" eyebrow="How a round works">
            Four steps, repeated every round. The raw data never leaves a client.
          </SectionTitle>
          <ol className="grid gap-8 sm:grid-cols-4">
            {steps.map(([n, title, tone, text], i) => (
              <li
                key={n}
                className="round-step space-y-3"
                style={{ "--i": i, "--tone": tone, "--next": steps[i + 1]?.[2] } as CSSProperties}
              >
                <span className="round-dot grid h-8 w-8 place-items-center rounded-full bg-(--tone) text-sm font-semibold text-background">
                  {n}
                </span>
                {i < steps.length - 1 && <span aria-hidden className="round-link" />}
                <h3 className="text-lg font-semibold text-(--tone)">{title}</h3>
                <p className="text-muted">{text}</p>
              </li>
            ))}
          </ol>
          <p className="text-muted">
            Two data sets are covered: tabular (Bank Marketing) and text (SMS Spam), in a local
            simulation mode and in a distributed mode over HTTPS.
          </p>
        </section>

        <section className="grid gap-10 lg:grid-cols-[1fr_2fr]">
          <div className="lg:sticky lg:top-24 lg:self-start">
            <SectionTitle outline="Weekly" eyebrow="Progress" from="left">
              What we built, week by week.
            </SectionTitle>
          </div>
          <ProgressTimeline updates={updates} />
        </section>
      </div>
    </>
  );
}
