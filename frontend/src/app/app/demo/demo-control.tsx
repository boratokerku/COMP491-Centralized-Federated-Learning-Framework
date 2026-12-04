"use client";

import { useEffect, useRef, useState } from "react";
import {
  Badge,
  Cell,
  Empty,
  Row,
  Section,
  Stat,
  Stats,
  Table,
} from "@/components/ui";

/** Shapes returned by deploy/demo/panel.py through /api/demo-panel. */
type DemoConfig = {
  name: string;
  run_name: string;
  task: "tabular" | "text";
  num_clients: number;
  strategy: string;
  mu: number | null;
  secure: boolean;
  secagg: boolean;
  rounds: {
    num_rounds: number;
    min_participants: number;
    round_deadline_s: number;
  };
};
type Info = {
  configs: DemoConfig[];
  gateway_url: string;
  web_url: string;
  demo_dir: string;
};
type Job = {
  name: string | null;
  step: string | null;
  error: string | null;
  done: boolean;
};
type Status = {
  job: Job;
  server: { service: string; state: string; status: string }[];
  procs: Record<string, { running: boolean; last: string }>;
  db: {
    run?: {
      run_id: string;
      name: string;
      status: string;
      model_version: number;
      failure_reason: string | null;
      num_rounds: string;
      strategy: string;
      mu: number | null;
      secure: boolean;
    } | null;
    rounds?: {
      round_id: number;
      state: string;
      failure_reason: string | null;
      participants: { id: string; status: string }[];
    }[];
    clients?: { id: string; status: string; seen_s: number | null }[] | null;
  };
  config: string | null;
  comparison: { task: string; configs: string[]; run_ids: string[] } | null;
};
type LogLine = { n: number; src: string; text: string };

const API = "/api/demo-panel";
const LIVENESS_S = 30;
const TONE = {
  green: "bg-green-950 text-green-300",
  red: "bg-danger-soft text-danger",
  amber: "bg-warning-soft text-warning",
  blue: "bg-accent-soft text-accent",
  gray: "bg-background text-muted",
};

function Pill({
  tone,
  children,
}: {
  tone: keyof typeof TONE;
  children: React.ReactNode;
}) {
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ${TONE[tone]}`}
    >
      {children}
    </span>
  );
}

function Button({
  onClick,
  disabled,
  variant = "secondary",
  className = "",
  children,
}: {
  onClick: () => void;
  disabled?: boolean;
  variant?: "primary" | "secondary" | "danger";
  className?: string;
  children: React.ReactNode;
}) {
  const style = {
    primary: "bg-accent text-background hover:opacity-90",
    secondary: "border border-border hover:bg-background",
    danger: "border border-danger/60 text-danger hover:bg-danger-soft",
  }[variant];
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className={`rounded-lg px-4 py-2 text-sm font-medium transition disabled:cursor-default disabled:opacity-40 ${style} ${className}`}
    >
      {children}
    </button>
  );
}

const TASK_LABEL: Record<string, string> = {
  tabular: "Tabular (bank marketing)",
  text: "Text (SMS spam)",
};

function strategyLabel(
  strategy: string,
  mu: number | null | undefined,
): string {
  return strategy === "fedprox" ? `FedProx (μ = ${mu})` : "FedAvg";
}

function securityLabel(secure: boolean): string {
  return secure
    ? "with security (clipping + DP + SecAgg+)"
    : "without security";
}

function siteIds(config: DemoConfig | undefined): string[] {
  if (!config) return [];
  const prefix = config.task === "text" ? "sms" : "bank";
  return Array.from({ length: config.num_clients }, (_, i) => `${prefix}-${i}`);
}

export function DemoControl() {
  const [info, setInfo] = useState<Info | null>(null);
  const [offline, setOffline] = useState(false);
  const [status, setStatus] = useState<Status | null>(null);
  const [configName, setConfigName] = useState<string>("");
  const [message, setMessage] = useState<string | null>(null);
  const [logs, setLogs] = useState<LogLine[]>([]);
  const [logFilter, setLogFilter] = useState("all");
  const after = useRef(0);
  const logBox = useRef<HTMLDivElement>(null);

  // The panel's configs and URLs; retried every few seconds until the panel answers.
  useEffect(() => {
    if (info) return;
    let stop = false;
    const load = () =>
      fetch(`${API}/info`, { cache: "no-store" })
        .then((res) =>
          res.ok ? (res.json() as Promise<Info>) : Promise.reject(),
        )
        .then((data) => {
          setInfo(data);
          setConfigName((current) => current || data.configs[0]?.name || "");
          setOffline(false);
        })
        .catch(() => {
          setOffline(true);
          if (!stop) setTimeout(load, 3000);
        });
    void load();
    return () => {
      stop = true;
    };
  }, [info]);

  useEffect(() => {
    if (!info) return;
    let stop = false;
    const poll = async () => {
      try {
        const res = await fetch(`${API}/status`, { cache: "no-store" });
        if (res.status === 503) throw new Error();
        if (res.ok) {
          const data: Status = await res.json();
          setStatus(data);
          if (data.config) setConfigName(data.config);
          setOffline(false);
        }
      } catch {
        setOffline(true);
      }
      if (!stop) setTimeout(poll, 2000);
    };
    const pollLogs = async () => {
      try {
        const res = await fetch(`${API}/logs?after=${after.current}`, {
          cache: "no-store",
        });
        if (res.ok) {
          const lines: LogLine[] = (await res.json()).lines;
          if (lines.length) {
            after.current = lines[lines.length - 1].n;
            setLogs((prev) => [...prev, ...lines].slice(-2000));
          }
        }
      } catch {
        /* the status poll reports the panel as offline */
      }
      if (!stop) setTimeout(pollLogs, 1000);
    };
    void poll();
    void pollLogs();
    return () => {
      stop = true;
    };
  }, [info]);

  useEffect(() => {
    const box = logBox.current;
    if (box && box.scrollTop + box.clientHeight >= box.scrollHeight - 60)
      box.scrollTop = box.scrollHeight;
  }, [logs, logFilter]);

  const command = async (path: string, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    setMessage(null);
    const res = await fetch(`${API}/${path}`, {
      method: "POST",
      cache: "no-store",
    }).catch(() => null);
    if (!res) return setMessage("The demo panel did not answer.");
    if (!res.ok) {
      const body = await res.json().catch(() => ({}));
      setMessage(body.detail ?? body.error ?? `HTTP ${res.status}`);
    }
  };

  if (offline && !status) {
    return (
      <Empty>
        The demo panel is not running on this machine. Start it from the
        repository root; this page connects as soon as it answers:
        <code className="mt-3 block font-mono text-xs text-foreground">
          backend/.venv/bin/python deploy/demo/panel.py --no-browser
        </code>
      </Empty>
    );
  }
  if (!info || !status) return <Empty>Connecting to the demo panel…</Empty>;

  const config =
    info.configs.find((c) => c.name === configName) ?? info.configs[0];
  const sites = siteIds(config);
  const job = status.job;
  const busy = !job.done;
  const run = status.db.run ?? null;
  const rounds = status.db.rounds ?? [];
  const seen = Object.fromEntries(
    (status.db.clients ?? []).map((c) => [c.id, c]),
  );
  const finished = rounds.filter(
    (r) => r.state === "DONE" || r.state === "FAILED",
  ).length;
  const succeeded = rounds.filter((r) => r.state === "DONE").length;
  const runSites = [
    ...new Set(rounds.flatMap((r) => r.participants.map((p) => p.id))),
  ].sort();
  const serverUp = status.server.some(
    (s) => s.service === "gateway" && s.state === "running",
  );
  const tasks = [...new Set(info.configs.map((c) => c.task))];
  const shownLogs = logs.filter(
    (l) => logFilter === "all" || l.src === logFilter,
  );

  return (
    <div className="space-y-8">
      {offline && (
        <Pill tone="red">Lost the connection to the demo panel; retrying…</Pill>
      )}

      <div className="space-y-4 rounded-xl border border-border bg-surface p-5">
        {tasks.map((task) => {
          const taskConfigs = info.configs.filter((c) => c.task === task);
          return (
            <div
              key={task}
              className="grid items-center gap-x-4 gap-y-2 md:grid-cols-[minmax(0,1fr)_13rem]"
            >
              <span className="text-xs font-medium uppercase tracking-wide text-muted md:col-span-2">
                {TASK_LABEL[task] ?? task}
              </span>
              <div className="flex flex-wrap gap-2">
                {taskConfigs.map((c) => {
                  const active = c.name === config?.name;
                  return (
                    <button
                      key={c.name}
                      type="button"
                      onClick={() => setConfigName(c.name)}
                      aria-pressed={active}
                      title={`${strategyLabel(c.strategy, c.mu)} · ${securityLabel(c.secure)} · ${c.rounds.num_rounds} rounds`}
                      className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-sm transition ${
                        active
                          ? "border-accent bg-accent-soft text-foreground"
                          : "border-border text-muted hover:bg-background hover:text-foreground"
                      }`}
                    >
                      {strategyLabel(c.strategy, c.mu)}
                      {c.secure && (
                        <span className="rounded-full bg-mint/15 px-1.5 text-xs text-mint">
                          + security
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
              <Button
                className="w-full whitespace-nowrap"
                disabled={busy}
                onClick={() =>
                  command(
                    `compare/${task}`,
                    `Run all ${taskConfigs.length} ${task} configs one after another (FedAvg / FedProx, without and with security)? Leave every site running so the comparison is fair.`,
                  )
                }
              >
                Run {task} comparison
              </Button>
            </div>
          );
        })}

        <p className="text-xs text-muted">
          Security = update clipping + local differential privacy + SecAgg+
          secure aggregation. Each run has {config?.rounds.num_rounds ?? 10}{" "}
          rounds.
        </p>

        <div className="flex flex-wrap items-center gap-3 border-t border-border pt-4">
          <Button
            variant="primary"
            disabled={busy || !config}
            onClick={() => command(`demo/${config.name}`)}
          >
            ▶ Start demo
          </Button>
          {config && (
            <span className="text-sm text-muted">
              {TASK_LABEL[config.task] ?? config.task} ·{" "}
              {strategyLabel(config.strategy, config.mu)} ·{" "}
              {securityLabel(config.secure)}
            </span>
          )}
          {status.comparison && status.comparison.run_ids.length > 0 && (
            <a
              href={`/app/compare?runs=${status.comparison.run_ids.join(",")}`}
              className="text-sm text-accent underline"
            >
              Compare {status.comparison.run_ids.length}/
              {status.comparison.configs.length} {status.comparison.task} runs →
            </a>
          )}
          <span className="ml-auto">
            {busy ? (
              <Pill tone="amber">
                {job.name}: {job.step}…
              </Pill>
            ) : job.error ? (
              <Pill tone="red">{job.error}</Pill>
            ) : job.name ? (
              <Pill tone="green">{job.name}: done</Pill>
            ) : (
              <Pill tone="gray">ready</Pill>
            )}
          </span>
          {message && (
            <p className="w-full text-sm text-danger" role="alert">
              {message}
            </p>
          )}
        </div>
      </div>

      <Stats>
        <Stat label="Server" hint={info.gateway_url}>
          {serverUp ? (
            <Badge value="RUNNING" />
          ) : (
            <Pill tone="red">stopped</Pill>
          )}
        </Stat>
        <Stat
          label="Run"
          hint={
            run
              ? `${strategyLabel(run.strategy, run.mu)} · ${run.secure ? "with security" : "without security"} · ${run.run_id.slice(0, 8)}`
              : "none yet"
          }
        >
          {run ? <Badge value={run.status} /> : "-"}
        </Stat>
        <Stat label="Rounds" hint={run ? `${succeeded} succeeded` : undefined}>
          {run ? `${finished} / ${run.num_rounds}` : "-"}
        </Stat>
        <Stat label="Global model" hint={run?.failure_reason ?? undefined}>
          {run ? `v${run.model_version}` : "-"}
        </Stat>
      </Stats>

      {run && (
        <div className="h-2 overflow-hidden rounded-full bg-surface">
          <div
            className="h-full bg-mint transition-all duration-500"
            style={{
              width: `${Math.min(100, (100 * finished) / Number(run.num_rounds))}%`,
            }}
          />
        </div>
      )}

      <Section
        title="Server"
        hint="The Docker stack on this machine: gateway, coordinator, PostgreSQL, Caddy, Grafana and this website."
      >
        <div className="flex flex-wrap gap-2">
          {status.server.length === 0 && <Pill tone="red">not running</Pill>}
          {status.server.map((s) => (
            <Pill
              key={s.service}
              tone={s.state === "running" ? "green" : "red"}
            >
              {s.service}: {s.state}
            </Pill>
          ))}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button disabled={busy} onClick={() => command("server/up")}>
            Start server
          </Button>
          <Button
            disabled={busy}
            onClick={() =>
              command(
                "server/build",
                "Rebuild the images? This takes a few minutes and restarts the services, including this website.",
              )
            }
          >
            Rebuild images
          </Button>
          <Button
            disabled={busy || !config}
            onClick={() => command(`run/${config.name}`)}
          >
            Start another run
          </Button>
          <Button
            disabled={busy || run?.status !== "COMPLETED"}
            onClick={() => run && command(`report/${run.run_id}`)}
          >
            Generate report
          </Button>
        </div>
      </Section>

      <Section
        title="Client sites"
        hint={`Each site is a separate cfl-client process with its own data partition. "Take down" sends Ctrl+C; a site not seen for ${LIVENESS_S} s is not selected for the next round.`}
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {sites.map((id, index) => {
            const proc = status.procs[id];
            const running = proc?.running ?? false;
            const s = seen[id];
            const seconds =
              s && s.seen_s !== null ? Math.max(0, Math.round(s.seen_s)) : null;
            return (
              <div
                key={id}
                className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-4"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">{id}</span>
                  {running ? (
                    <Pill tone="green">running</Pill>
                  ) : proc ? (
                    <Pill tone="red">down</Pill>
                  ) : (
                    <Pill tone="gray">not started</Pill>
                  )}
                </div>
                <div className="text-sm text-muted">
                  {seconds === null ? (
                    "not seen by the server yet"
                  ) : (
                    <>
                      <Pill tone={seconds <= LIVENESS_S ? "green" : "amber"}>
                        {seconds <= LIVENESS_S ? "live" : "not seen"}
                      </Pill>{" "}
                      last seen {seconds} s ago
                    </>
                  )}
                </div>
                <p className="line-clamp-2 min-h-8 break-all font-mono text-xs text-muted">
                  {proc?.last || "-"}
                </p>
                <div className="mt-auto flex gap-2">
                  <Button
                    disabled={running}
                    onClick={() =>
                      command(`clients/${config.name}/${index}/start`)
                    }
                  >
                    Start
                  </Button>
                  <Button
                    variant="danger"
                    disabled={!running}
                    onClick={() =>
                      command(`clients/${config.name}/${index}/stop`)
                    }
                  >
                    Take down
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
        <div>
          <Button
            variant="danger"
            onClick={() => command("stop", "Stop every client site?")}
          >
            Stop all sites
          </Button>
        </div>
      </Section>

      <Section
        title="Rounds"
        hint="Newest first. Sites that took part in the run but were not selected for a round are listed as not selected."
      >
        {rounds.length === 0 ? (
          <Empty>No rounds yet.</Empty>
        ) : (
          <Table head={["Round", "State", "Participants"]}>
            {[...rounds].reverse().map((r) => {
              const chosen = new Set(r.participants.map((p) => p.id));
              return (
                <Row key={r.round_id}>
                  <Cell>{r.round_id}</Cell>
                  <Cell>
                    <Badge value={r.state} />
                    {r.failure_reason && (
                      <div className="mt-1 text-xs text-muted">
                        {r.failure_reason}
                      </div>
                    )}
                  </Cell>
                  <Cell>
                    <div className="flex flex-wrap gap-1.5">
                      {r.participants.map((p) => (
                        <span
                          key={p.id}
                          className="inline-flex items-center gap-1 text-xs"
                        >
                          <span className="font-mono">{p.id}</span>
                          <Badge value={p.status} />
                        </span>
                      ))}
                      {runSites
                        .filter((id) => !chosen.has(id))
                        .map((id) => (
                          <span
                            key={id}
                            className="inline-flex items-center gap-1 text-xs"
                          >
                            <span className="font-mono text-muted">{id}</span>
                            <Pill tone="gray">not selected</Pill>
                          </span>
                        ))}
                    </div>
                  </Cell>
                </Row>
              );
            })}
          </Table>
        )}
      </Section>

      <Section
        title="Logs"
        hint="Output of the panel, the coordinator and every client site."
      >
        <div className="flex flex-wrap gap-1.5">
          {["all", "panel", "coordinator", ...sites].map((name) => (
            <button
              key={name}
              type="button"
              onClick={() => setLogFilter(name)}
              className={`rounded-full px-3 py-1 text-xs transition ${
                logFilter === name
                  ? "bg-accent text-background"
                  : "border border-border text-muted hover:text-foreground"
              }`}
            >
              {name}
            </button>
          ))}
          <button
            type="button"
            onClick={async () => {
              await command("logs/clear");
              setLogs([]);
            }}
            className="ml-auto rounded-full border border-border px-3 py-1 text-xs text-muted transition hover:text-foreground"
          >
            Clear logs
          </button>
        </div>
        <div
          ref={logBox}
          className="h-80 overflow-auto whitespace-pre-wrap break-all rounded-xl border border-border bg-background p-3 font-mono text-xs leading-relaxed"
        >
          {shownLogs.slice(-600).map((l) => (
            <div key={l.n}>
              <span className="text-accent">[{l.src}]</span>{" "}
              <span
                className={
                  /^!!|error|traceback|refused|rejected/i.test(l.text)
                    ? "text-danger"
                    : "text-muted"
                }
              >
                {l.text}
              </span>
            </div>
          ))}
        </div>
      </Section>
    </div>
  );
}
