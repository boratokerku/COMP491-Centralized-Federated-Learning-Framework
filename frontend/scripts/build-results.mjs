// Builds src/content/results.json for the public Results page from the comparison runs in
// ../results/comparison. The website image only contains frontend/, so the numbers are copied
// in here. Run from frontend/ after the experiments change: node scripts/build-results.mjs
import { readFileSync, writeFileSync } from "node:fs";

const root = new URL("../../results/comparison/", import.meta.url);
const read = (path) => readFileSync(new URL(path, root), "utf8");

// Cases left out of the page. None at the moment.
const SKIP = {};

const METRICS = ["f1", "roc_auc", "pr_auc", "accuracy"];

function build(task) {
  const skip = SKIP[task] ?? (() => false);
  const [header, ...lines] = read(`${task}/summary.csv`).trim().split(/\r?\n/);
  const columns = header.split(",");
  const { runs } = JSON.parse(read(`${task}/results.json`));
  const cases = {};

  for (const line of lines) {
    const row = Object.fromEntries(line.split(",").map((v, i) => [columns[i], v]));
    // local_only_client_test is scored on other test data, so it is not comparable.
    if (row.case === "local_only_client_test" || skip(row.case)) continue;

    const entry = {};
    for (const m of METRICS) entry[m] = [Number(row[`${m}_mean`]), Number(row[`${m}_std`])];

    // Global F1 per round, averaged over the seeds (federated runs only).
    const seeds = runs[row.case];
    if (Array.isArray(seeds) && seeds[0].rounds) {
      entry.f1_per_round = seeds[0].rounds.map((_, i) =>
        Number((seeds.reduce((sum, s) => sum + s.rounds[i].f1, 0) / seeds.length).toFixed(4)),
      );
    }
    cases[row.case] = entry;
  }
  return cases;
}

/** F1 and ROC-AUC (mean, std) of every case in ../results/<dir>/<task>/summary.csv. */
function summary(dir, task) {
  const file = new URL(`../../results/${dir}/${task}/summary.csv`, import.meta.url);
  const [header, ...lines] = readFileSync(file, "utf8").trim().split(/\r?\n/);
  const columns = header.split(",");
  const cases = {};
  for (const line of lines) {
    const row = Object.fromEntries(line.split(",").map((v, i) => [columns[i], v]));
    if (row.case.startsWith("local_only") || row.case === "centralized") continue;
    cases[row.case] = {
      f1: [Number(row.f1_mean), Number(row.f1_std)],
      roc_auc: [Number(row.roc_auc_mean), Number(row.roc_auc_std)],
    };
  }
  return cases;
}

const out = { tabular: build("tabular"), text: build("text") };
// One malicious client (poisoning) and the privacy modes (SecAgg+ with noise), per task.
const extra = {
  poisoning: { tabular: summary("poisoning", "tabular"), text: summary("poisoning", "text") },
  privacy: { tabular: summary("privacy", "tabular"), text: summary("privacy", "text") },
};
const dest = (name) => new URL(`../src/content/${name}`, import.meta.url);
writeFileSync(dest("results.json"), JSON.stringify(out, null, 1) + "\n");
writeFileSync(dest("results-extra.json"), JSON.stringify(extra, null, 1) + "\n");
console.log(Object.entries(out).map(([t, c]) => `${t}: ${Object.keys(c).join(", ")}`).join("\n"));
