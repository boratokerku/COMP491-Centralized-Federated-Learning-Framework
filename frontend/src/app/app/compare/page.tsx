import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { LineChart, type Series } from "@/components/line-chart";
import { Badge, Card, Cell, Empty, PageHeader, Row, Section, Table } from "@/components/ui";
import results from "@/content/results.json";
import { requireUser } from "@/lib/auth/guard";
import { fmtBytes, fmtNumber, fmtTime, formatStrategy, shortId } from "@/lib/format";
import {
  type CompareRun,
  compareCandidates,
  compareRuns,
  compareSeries,
  compareUploadBytes,
  isUuid,
} from "@/lib/queries";

export const metadata: Metadata = { title: "Compare" };

const MAX_RUNS = 10;
const METRICS: { name: string; label: string; baseline?: string; lowerIsBetter?: boolean }[] = [
  { name: "global_f1", label: "F1", baseline: "f1" },
  { name: "global_roc_auc", label: "ROC-AUC", baseline: "roc_auc" },
  { name: "global_pr_auc", label: "PR-AUC", baseline: "pr_auc" },
  { name: "global_accuracy", label: "Accuracy", baseline: "accuracy" },
  { name: "global_loss", label: "Loss", lowerIsBetter: true },
];

type Baselines = Record<string, Record<string, Record<string, [number, number]>>>;
const BASELINES = results as unknown as Baselines;

const strategyLabel = (r: CompareRun) => formatStrategy(r.strategy, r);
const securityLabel = (r: CompareRun) => (r.secure ? "with security" : "without security");
const runLabel = (r: CompareRun) => `${strategyLabel(r)} · ${securityLabel(r)} · ${shortId(r.run_id)}`;
const comboKey = (r: CompareRun) => `${r.task_name}|${r.strategy}|${r.mu ?? ""}|${r.server_lr ?? ""}|${r.secure}`;

/** Without a selection: the newest finished run of each strategy/security combination of the
 * task of the newest finished run (what "Run comparison set" in Demo control produces). */
function defaultSelection(candidates: CompareRun[]): string[] {
  const finished = candidates.filter((r) => r.status === "COMPLETED");
  const task = finished[0]?.task_name;
  const seen = new Set<string>();
  const picked: string[] = [];
  for (const r of finished) {
    if (r.task_name !== task || seen.has(comboKey(r))) continue;
    seen.add(comboKey(r));
    picked.push(r.run_id);
  }
  return picked.slice(0, 6);
}

function pct(from: number | null, to: number | null): string {
  if (from === null || to === null || from === 0) return "-";
  const change = ((to - from) / from) * 100;
  return `${change >= 0 ? "+" : ""}${change.toFixed(1)}%`;
}

function delta(from: number | undefined, to: number | undefined): ReactNode {
  if (from === undefined || to === undefined) return "-";
  const d = to - from;
  const tone = Math.abs(d) < 0.005 ? "text-muted" : d > 0 ? "text-green-300" : "text-danger";
  return (
    <>
      {fmtNumber(from)} → {fmtNumber(to)}{" "}
      <span className={tone}>
        ({d >= 0 ? "+" : ""}
        {d.toFixed(3)})
      </span>
    </>
  );
}

const Best = ({ on, children }: { on: boolean; children: ReactNode }) =>
  on ? <span className="font-semibold text-mint">{children}</span> : <>{children}</>;

export default async function Compare({ searchParams }: PageProps<"/app/compare">) {
  await requireUser("/app/compare");
  const params = await searchParams;
  const wanted = [params.runs]
    .flat()
    .flatMap((v) => (typeof v === "string" ? v.split(",") : []))
    .filter(isUuid);
  const metric = METRICS.find((m) => m.name === params.metric) ?? METRICS[0];

  const candidates = await compareCandidates();
  const ids = (wanted.length ? [...new Set(wanted)] : defaultSelection(candidates)).slice(0, MAX_RUNS);
  const runs = await compareRuns(ids);
  const ids2 = runs.map((r) => r.run_id);
  const [series, uploads] = await Promise.all([
    compareSeries(ids2, [...METRICS.map((m) => m.name), "round_duration_ms"]),
    compareUploadBytes(ids2),
  ]);

  // run_id -> metric -> [round, value][]
  const byRun = new Map<string, Map<string, [number, number][]>>();
  for (const s of series) {
    const metrics = byRun.get(s.run_id) ?? new Map<string, [number, number][]>();
    metrics.set(s.metric_name, [...(metrics.get(s.metric_name) ?? []), [s.round_id, s.value]]);
    byRun.set(s.run_id, metrics);
  }
  const points = (runId: string, name: string) => byRun.get(runId)?.get(name) ?? [];
  const final = (runId: string, name: string) => points(runId, name).at(-1)?.[1];
  const best = (runId: string, name: string, lower = false) => {
    const values = points(runId, name).map(([, v]) => v);
    if (!values.length) return undefined;
    return lower ? Math.min(...values) : Math.max(...values);
  };
  const columnBest = (fn: (r: CompareRun) => number | undefined | null, lower = false) => {
    const values = runs.map(fn).filter((v): v is number => typeof v === "number");
    if (values.length < 2) return undefined;
    return lower ? Math.min(...values) : Math.max(...values);
  };

  const tasks = [...new Set(runs.map((r) => r.task_name))];
  const task = tasks.length === 1 ? tasks[0] : null;
  const maxRound = Math.max(1, ...runs.map((r) => points(r.run_id, metric.name).at(-1)?.[0] ?? 0));

  const metricSeries: Series[] = runs.map((r) => ({
    label: runLabel(r),
    points: points(r.run_id, metric.name).map(([x, y]) => ({ x, y })),
  }));
  if (task && metric.baseline) {
    for (const [key, label] of [
      ["centralized", "Centralized baseline (simulation)"],
      ["local_only", "Local-only baseline (simulation)"],
    ] as const) {
      const value = BASELINES[task]?.[key]?.[metric.baseline]?.[0];
      if (value !== undefined) {
        metricSeries.push({ label, points: [{ x: 1, y: value }, { x: maxRound, y: value }] });
      }
    }
  }
  const durationSeries: Series[] = runs.map((r) => ({
    label: runLabel(r),
    points: points(r.run_id, "round_duration_ms").map(([x, y]) => ({ x, y: y / 1000 })),
  }));
  const uploadSeries: Series[] = runs.map((r) => ({
    label: runLabel(r),
    points: uploads.filter((u) => u.run_id === r.run_id).map((u) => ({ x: u.round_id, y: u.value })),
  }));

  // Security effect: same task and strategy (and mu, server_lr), one run with security and one without.
  const pairs: { off: CompareRun; on: CompareRun }[] = [];
  const groups = new Map<string, { off?: CompareRun; on?: CompareRun }>();
  for (const r of runs) {
    const key = `${r.task_name}|${r.strategy}|${r.mu ?? ""}|${r.server_lr ?? ""}`;
    const g = groups.get(key) ?? {};
    if (r.secure) g.on = r;
    else g.off = r;
    groups.set(key, g);
  }
  for (const g of groups.values()) if (g.on && g.off) pairs.push({ off: g.off, on: g.on });

  const href = (metricName: string) =>
    `/app/compare?${new URLSearchParams({ runs: ids2.join(","), metric: metricName })}`;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Compare"
        description="Aggregation strategies (FedAvg, FedProx, FedAdam, FedNova, FedMedian), with and without the security extension, against the centralized and local-only baselines. Every number is measured on the server's held-out test set."
      />

      <details className="rounded-xl border border-border bg-surface p-4" open={runs.length === 0}>
        <summary className="cursor-pointer text-sm font-medium">
          Choose runs ({runs.length} selected, up to {MAX_RUNS})
        </summary>
        <form method="get" action="/app/compare" className="mt-4 space-y-4">
          <input type="hidden" name="metric" value={metric.name} />
          <div className="max-h-80 overflow-auto rounded-lg border border-border">
            <table className="w-full text-left text-sm">
              <tbody>
                {candidates.map((r) => (
                  <tr key={r.run_id} className="border-b border-border last:border-0">
                    <td className="px-3 py-2">
                      <input
                        type="checkbox"
                        name="runs"
                        value={r.run_id}
                        defaultChecked={ids2.includes(r.run_id)}
                        aria-label={`Select ${r.name}`}
                      />
                    </td>
                    <td className="px-3 py-2 font-medium">{r.name}</td>
                    <td className="px-3 py-2">{r.task_name}</td>
                    <td className="px-3 py-2">{strategyLabel(r)}</td>
                    <td className="px-3 py-2">{r.secure ? "security on" : "security off"}</td>
                    <td className="px-3 py-2">
                      <Badge value={r.status} />
                    </td>
                    <td className="px-3 py-2 text-muted">{fmtTime(r.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button type="submit" className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-background hover:opacity-90">
            Compare selected runs
          </button>
        </form>
      </details>

      {runs.length === 0 ? (
        <Empty>
          No runs selected. Choose runs above, or start a comparison set from{" "}
          <Link href="/app/demo" className="text-accent underline">
            Demo control
          </Link>
          .
        </Empty>
      ) : (
        <>
          {tasks.length > 1 && (
            <p className="rounded-lg bg-warning-soft px-4 py-2 text-sm text-warning">
              The selected runs use different datasets ({tasks.join(", ")}); their metrics are not comparable and the
              baselines are hidden.
            </p>
          )}

          <Section title="Summary" hint="Final = after the last round; best = best round. The best value of each column is highlighted.">
            <Table
              head={["Run", "Strategy", "Security", "Rounds", "Final F1", "Best F1", "ROC-AUC", "PR-AUC", "Accuracy", "Avg round", "Traffic", "Dropouts"]}
            >
              {(() => {
                const top = {
                  f1: columnBest((r) => final(r.run_id, "global_f1")),
                  bestF1: columnBest((r) => best(r.run_id, "global_f1")),
                  roc: columnBest((r) => final(r.run_id, "global_roc_auc")),
                  pr: columnBest((r) => final(r.run_id, "global_pr_auc")),
                  acc: columnBest((r) => final(r.run_id, "global_accuracy")),
                  round: columnBest((r) => r.avg_round_ms, true),
                  bytes: columnBest((r) => r.total_bytes, true),
                };
                return runs.map((r) => (
                  <Row key={r.run_id}>
                    <Cell>
                      <Link href={`/app/runs/${r.run_id}`} className="text-accent hover:underline">
                        {r.name}
                      </Link>
                      <div className="font-mono text-xs text-muted">{shortId(r.run_id)}</div>
                    </Cell>
                    <Cell>{strategyLabel(r)}</Cell>
                    <Cell>{r.secure ? <Badge value="ON" /> : <span className="text-muted">off</span>}</Cell>
                    <Cell>
                      {r.rounds_done}/{r.num_rounds}
                      {r.rounds_failed > 0 && <div className="text-xs text-danger">{r.rounds_failed} failed</div>}
                      {r.status !== "COMPLETED" && (
                        <div className="mt-1">
                          <Badge value={r.status} />
                        </div>
                      )}
                    </Cell>
                    <Cell>
                      <Best on={final(r.run_id, "global_f1") === top.f1}>{fmtNumber(final(r.run_id, "global_f1"))}</Best>
                    </Cell>
                    <Cell>
                      <Best on={best(r.run_id, "global_f1") === top.bestF1}>{fmtNumber(best(r.run_id, "global_f1"))}</Best>
                    </Cell>
                    <Cell>
                      <Best on={final(r.run_id, "global_roc_auc") === top.roc}>{fmtNumber(final(r.run_id, "global_roc_auc"))}</Best>
                    </Cell>
                    <Cell>
                      <Best on={final(r.run_id, "global_pr_auc") === top.pr}>{fmtNumber(final(r.run_id, "global_pr_auc"))}</Best>
                    </Cell>
                    <Cell>
                      <Best on={final(r.run_id, "global_accuracy") === top.acc}>{fmtNumber(final(r.run_id, "global_accuracy"))}</Best>
                    </Cell>
                    <Cell>
                      <Best on={r.avg_round_ms === top.round}>
                        {r.avg_round_ms === null ? "-" : `${(r.avg_round_ms / 1000).toFixed(1)} s`}
                      </Best>
                    </Cell>
                    <Cell>
                      <Best on={r.total_bytes === top.bytes}>{fmtBytes(r.total_bytes)}</Best>
                    </Cell>
                    <Cell>{r.dropouts}</Cell>
                  </Row>
                ));
              })()}
            </Table>
            {task && (
              <p className="text-xs text-muted">
                Baselines on the same test set, from the simulation study (3 seeds, results/comparison/{task}): centralized F1{" "}
                {fmtNumber(BASELINES[task]?.centralized?.f1?.[0])}, local-only F1 {fmtNumber(BASELINES[task]?.local_only?.f1?.[0])}.
              </p>
            )}
          </Section>

          <Section
            title="Effect of security"
            hint="Runs with the same dataset and strategy, once with privacy.enabled off and once on (clipping, local DP noise, SecAgg+ masking, dynamic trust weights): what the protection costs in model quality, time and traffic."
          >
            {pairs.length === 0 ? (
              <Empty>
                Select two runs with the same strategy, one with security and one without, to see its effect.
              </Empty>
            ) : (
              <Table head={["Strategy", "Final F1", "Final ROC-AUC", "Final PR-AUC", "Avg round time", "Traffic"]}>
                {pairs.map(({ off, on }) => (
                  <Row key={`${off.run_id}-${on.run_id}`}>
                    <Cell>
                      {strategyLabel(off)}
                      <div className="text-xs text-muted">
                        off {shortId(off.run_id)} → on {shortId(on.run_id)}
                      </div>
                    </Cell>
                    <Cell>{delta(final(off.run_id, "global_f1"), final(on.run_id, "global_f1"))}</Cell>
                    <Cell>{delta(final(off.run_id, "global_roc_auc"), final(on.run_id, "global_roc_auc"))}</Cell>
                    <Cell>{delta(final(off.run_id, "global_pr_auc"), final(on.run_id, "global_pr_auc"))}</Cell>
                    <Cell>
                      {off.avg_round_ms === null || on.avg_round_ms === null
                        ? "-"
                        : `${(off.avg_round_ms / 1000).toFixed(1)} s → ${(on.avg_round_ms / 1000).toFixed(1)} s (${pct(off.avg_round_ms, on.avg_round_ms)})`}
                    </Cell>
                    <Cell>
                      {fmtBytes(off.total_bytes)} → {fmtBytes(on.total_bytes)} ({pct(off.total_bytes, on.total_bytes)})
                    </Cell>
                  </Row>
                ))}
              </Table>
            )}
          </Section>

          <Section title={`${metric.label} per round`} hint="Global model on the server's held-out test set after each round.">
            <div className="flex flex-wrap gap-1.5">
              {METRICS.map((m) => (
                <Link
                  key={m.name}
                  href={href(m.name)}
                  className={`rounded-full px-3 py-1 text-xs transition ${
                    m.name === metric.name ? "bg-accent text-background" : "border border-border text-muted hover:text-foreground"
                  }`}
                >
                  {m.label}
                </Link>
              ))}
            </div>
            <Card>
              <LineChart
                title={`${metric.label} per round`}
                series={metricSeries}
                yLabel={metric.label}
                {...(metric.lowerIsBetter ? {} : { yMin: 0, yMax: 1 })}
              />
            </Card>
          </Section>

          <Section title="System cost per round" hint="How long each round took end to end, and how many bytes of model updates the clients uploaded.">
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <LineChart title="Round duration" series={durationSeries} yLabel="seconds" yMin={0} />
              </Card>
              <Card>
                <LineChart title="Update bytes uploaded" series={uploadSeries} yLabel="bytes" yMin={0} />
              </Card>
            </div>
          </Section>

          <p className="text-xs text-muted">
            A fair comparison uses runs with the same dataset, seed, partitions and number of rounds, and no sites taken
            down on purpose: the comparison set in Demo control starts them that way.
          </p>
        </>
      )}
    </div>
  );
}
