import type { Metadata } from "next";
import { LineChart } from "@/components/line-chart";
import { Card, Cell, PageHeader, Row, Table } from "@/components/ui";
import { REPO_URL } from "@/content/site";
import results from "@/content/results.json";
import extra from "@/content/results-extra.json";

export const metadata: Metadata = { title: "Results" };

const blob = (path: string) => `${REPO_URL}/blob/main/${path}`;

type Case = {
  f1: number[];
  roc_auc: number[];
  pr_auc: number[];
  accuracy: number[];
  f1_per_round?: number[];
};

const METRICS = ["f1", "roc_auc", "pr_auc", "accuracy"] as const;

// Table order and names. A case that is not in results.json is left out.
const LABELS: [string, string][] = [
  ["fedavg_iid", "FedAvg, IID"],
  ["fedprox_mu0.001_iid", "FedProx μ=0.001, IID"],
  ["fedprox_mu0.01_iid", "FedProx μ=0.01, IID"],
  ["fedprox_mu0.1_iid", "FedProx μ=0.1, IID"],
  ["fedprox_mu0.5_iid", "FedProx μ=0.5, IID"],
  ["fedadam_lr0.01_iid", "FedAdam η=0.01, IID"],
  ["fedadam_lr0.03_iid", "FedAdam η=0.03, IID"],
  ["fednova_iid", "FedNova, IID"],
  ["fedmedian_iid", "FedMedian, IID"],
  ["fedavg_label_skew", "FedAvg, label skew"],
  ["fedprox_mu0.001_label_skew", "FedProx μ=0.001, label skew"],
  ["fedprox_mu0.01_label_skew", "FedProx μ=0.01, label skew"],
  ["fedprox_mu0.1_label_skew", "FedProx μ=0.1, label skew"],
  ["fedprox_mu0.5_label_skew", "FedProx μ=0.5, label skew"],
  ["fedadam_lr0.01_label_skew", "FedAdam η=0.01, label skew"],
  ["fedadam_lr0.03_label_skew", "FedAdam η=0.03, label skew"],
  ["fednova_label_skew", "FedNova, label skew"],
  ["fedmedian_label_skew", "FedMedian, label skew"],
  ["centralized", "Centralized (pooled data)"],
  ["local_only", "Local only (mean of 4 clients)"],
];

const datasets: {
  key: keyof typeof results;
  title: string;
  about: string;
  findings: string[];
}[] = [
  {
    key: "tabular",
    title: "Bank Marketing (tabular)",
    about: "Predicts whether a customer says yes to a bank offer. About 11% of the rows are “yes”.",
    findings: [
      "With IID clients, all five methods (FedAvg, FedProx, FedAdam, FedNova, FedMedian) score within 0.002 F1 of each other (0.515 to 0.517). That is at least as high as the pooled-data baseline (0.505) and above clients that train alone (0.448).",
      "With label-skewed clients, FedAvg and FedProx drop to about 0.46 to 0.48 F1. FedNova (0.503) and FedMedian (0.501) hold up best, on a level with the pooled-data baseline.",
      "FedAdam does not beat FedAvg here: under label skew its F1 is 0.466 and its accuracy falls to 0.842 (FedAvg: 0.882).",
    ],
  },
  {
    key: "text",
    title: "SMS Spam (text)",
    about: "Classifies SMS messages as spam or not. About 13% of the messages are spam after removing duplicates.",
    findings: [
      "With IID clients, FedAvg, FedProx, FedNova and FedMedian score between 0.919 and 0.926 F1, as high as the pooled-data baseline (0.925) and well above clients that train alone (0.875). FedAdam is slightly lower (0.918).",
      "Label skew costs little: FedAvg and FedProx stay at 0.92. FedNova is the highest (0.936). FedMedian drops the most (0.894) and varies more between seeds.",
    ],
  },
];

const limits = [
  "Each result is the mean ± standard deviation of three seeds on one data split. Small differences can be noise.",
  "Training settings were chosen using the same held-out test set, so the scores are likely a little optimistic.",
  "The centralized and local-only baselines were not tuned separately. A federated score close to or above the centralized one does not show that federated training beats pooling the data.",
  "The main comparison does not use the optional privacy modes. The privacy table below does.",
];

const links = [
  { label: "Experiment notes", href: blob("planning/data.md") },
  { label: "Raw result files", href: `${REPO_URL}/tree/main/results` },
];

/** One line per federated method, F1 of the global model after each round. */
function roundSeries(cases: Record<string, Case>, suffix: string) {
  return LABELS.flatMap(([key, label]) => {
    const rounds = key.endsWith(suffix) ? cases[key]?.f1_per_round : undefined;
    return rounds
      ? [{ label: label.split(",")[0], points: rounds.map((y, i) => ({ x: i + 1, y })) }]
      : [];
  });
}

export default function Results() {
  return (
    <div className="space-y-10">
      <PageHeader
        variant="public"
        eyebrow="Results"
        title="Results"
        description="Federated training with four clients over 20 rounds, compared with training on pooled data and training alone. Scores are measured on a test set that no client trains on."
      />

      {datasets.map((d) => {
        const cases: Record<string, Case> = results[d.key];
        const charts = [
          ["IID clients", roundSeries(cases, "_iid")],
          ["Label-skewed clients", roundSeries(cases, "_label_skew")],
        ] as const;
        return (
          <section key={d.key} className="space-y-4">
            <div className="space-y-1">
              <h2 className="t-h2">{d.title}</h2>
              <p className="mt-3 max-w-[65ch] text-base text-text-2">{d.about}</p>
            </div>

            <ul className="max-w-[65ch] list-disc space-y-1.5 pl-5 text-base text-text-2">
              {d.findings.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>

            <Table head={["Setup", "F1", "ROC-AUC", "PR-AUC", "Accuracy"]}>
              {LABELS.filter(([key]) => cases[key]).map(([key, label]) => (
                <Row key={key}>
                  <Cell>{label}</Cell>
                  {METRICS.map((m) => (
                    <Cell key={m}>
                      <span className="whitespace-nowrap tabular-nums">
                        {cases[key][m][0].toFixed(3)}
                        <span className="text-xs text-text-3"> ± {cases[key][m][1].toFixed(3)}</span>
                      </span>
                    </Cell>
                  ))}
                </Row>
              ))}
            </Table>

            <div className="grid gap-4 lg:grid-cols-2">
              {charts
                .filter(([, series]) => series.length)
                .map(([title, series]) => (
                  <Card key={title}>
                    <LineChart title={`F1 per round, ${title}`} series={series} yLabel="F1" yMin={0} yMax={1} />
                  </Card>
                ))}
            </div>
          </section>
        );
      })}

      <Robustness />

      <PrivacyResults />

      <Card>
        <h2 className="t-h3">How to read these numbers</h2>
        <p className="mt-3 text-[15px] text-text-2">
          IID means every client has the same share of each class. With label skew, the class shares differ strongly
          between clients (Dirichlet split, α = 0.3). The baselines use the IID client splits.
        </p>
        <ul className="mt-3 list-disc space-y-1.5 pl-5 text-[15px] text-text-2">
          {limits.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
        <ul className="mt-4 space-y-1 text-sm">
          {links.map((l) => (
            <li key={l.href}>
              <a href={l.href} target="_blank" rel="noopener noreferrer" className="text-link hover:text-text">
                {l.label} &rarr;
              </a>
            </li>
          ))}
        </ul>
      </Card>

      <section className="space-y-2">
        <h2 className="t-h2">Poster and demo video</h2>
        <p className="text-[15px] text-text-2">They will be published here when they are ready.</p>
      </section>
    </div>
  );
}

type F = { f1: number[] };

const fmt = (c?: F) =>
  c ? (
    <span className="whitespace-nowrap tabular-nums">
      {c.f1[0].toFixed(3)}
      <span className="text-xs text-text-3"> ± {c.f1[1].toFixed(3)}</span>
    </span>
  ) : (
    "-"
  );

const TASKS = [
  ["text", "SMS Spam (text)"],
  ["tabular", "Bank Marketing (tabular)"],
] as const;

const NAMES: Record<string, string> = {
  fedavg: "FedAvg",
  fedprox: "FedProx",
  fedadam: "FedAdam",
  fednova: "FedNova",
  fedmedian: "FedMedian",
};

/** One malicious client: F1 per method for each attack, with IID and label-skewed clients. */
function Robustness() {
  const attacks: [string, string][] = [
    ["none", "No attack"],
    ["label_flip", "Label flip"],
    ["sign_flip_x1", "Sign flip ×1"],
    ["sign_flip_x5", "Sign flip ×5"],
  ];
  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h2 className="t-h2">One malicious client</h2>
        <p className="max-w-[65ch] text-base text-text-2">
          One of the four clients (client_3) attacks the training. “Label flip” trains on flipped labels. “Sign flip”
          uploads its update with the sign reversed, ×1 or ×5 as large. Numbers are F1 on the held-out test set.
        </p>
      </div>
      <ul className="max-w-[65ch] list-disc space-y-1.5 pl-5 text-base text-text-2">
        <li>
          With IID clients, FedMedian is the only method that holds up against a strong attack. On SMS Spam it keeps
          0.860 F1 under sign flip ×5 while FedAvg falls to 0.022. On Bank Marketing it keeps 0.503.
        </li>
        <li>
          With label-skewed clients on SMS Spam, no method is safe: honest clients already disagree, so the median
          cannot tell them from the attacker (FedMedian drops to 0.000 F1 under sign flip).
        </li>
        <li>FedMedian cannot be combined with the privacy extension, because it needs each client&apos;s own update.</li>
      </ul>
      {TASKS.map(([task, title]) => {
        const cases = extra.poisoning[task] as Record<string, F>;
        return (
          <div key={task} className="space-y-2">
            <h3 className="t-h3">{title}</h3>
            <Table head={["Method", "Clients", ...attacks.map(([, l]) => l)]}>
              {["iid", "label_skew"].flatMap((split) =>
                ["fedavg", "fedadam", "fednova", "fedmedian"].map((st) => (
                  <Row key={`${split}-${st}`}>
                    <Cell>{NAMES[st]}</Cell>
                    <Cell>{split === "iid" ? "IID" : "Label skew"}</Cell>
                    {attacks.map(([a]) => (
                      <Cell key={a}>{fmt(cases[`${st}_${split}_${a}`])}</Cell>
                    ))}
                  </Row>
                )),
              )}
            </Table>
          </div>
        );
      })}
    </section>
  );
}

/** F1 without privacy next to F1 with clipping, noise and SecAgg+, per method. */
function PrivacyResults() {
  // The runs without privacy use the same settings (μ, η) as the privacy run they sit next to.
  const pair = (plain: Record<string, F>, priv: Record<string, F>, st: string, split: string) => {
    const key = Object.keys(priv).find((k) => k.startsWith(`${st}_`) && k.endsWith(`_${split}_secagg_dp`));
    return key ? [plain[key.replace("_secagg_dp", "")], priv[key]] : [undefined, undefined];
  };
  return (
    <section className="space-y-4">
      <div className="space-y-1">
        <h2 className="t-h2">With the privacy modes on</h2>
        <p className="max-w-[65ch] text-base text-text-2">
          The same methods with clipping, noise and secure aggregation (SecAgg+) switched on, next to the runs without
          them. The noise does not come with a formal privacy guarantee.
        </p>
      </div>
      {TASKS.map(([task, title]) => {
        const plain = results[task] as unknown as Record<string, F>;
        const priv = extra.privacy[task] as Record<string, F>;
        return (
          <div key={task} className="space-y-2">
            <h3 className="t-h3">{title}</h3>
            <Table head={["Method", "IID", "IID + privacy", "Label skew", "Label skew + privacy"]}>
              {["fedavg", "fedprox", "fedadam", "fednova"].map((st) => {
                const [iid, iidP] = pair(plain, priv, st, "iid");
                const [skew, skewP] = pair(plain, priv, st, "label_skew");
                return (
                  <Row key={st}>
                    <Cell>{NAMES[st]}</Cell>
                    <Cell>{fmt(iid)}</Cell>
                    <Cell>{fmt(iidP)}</Cell>
                    <Cell>{fmt(skew)}</Cell>
                    <Cell>{fmt(skewP)}</Cell>
                  </Row>
                );
              })}
            </Table>
          </div>
        );
      })}
    </section>
  );
}
