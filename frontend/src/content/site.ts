export const REPO_URL =
  "https://github.com/boratokerku/COMP491-Centralized-Federated-Learning-Framework";

export const nav = [
  { href: "/", label: "Home", hover: "var(--danger)" },
  { href: "/demo", label: "How it works", hover: "var(--warning)" },
  { href: "/docs", label: "Documentation", hover: "var(--mint)" },
  { href: "/results", label: "Results", hover: "var(--accent)" },
  { href: "/team", label: "Team", hover: "var(--lilac)" },
];

export const team = [
  {
    name: "Bora Toker",
    email: "btoker23@ku.edu.tr",
    role: "Aggregator, coordinator, gateway, shared client runtime, deployment",
  },
  {
    name: "Enes Tunç",
    email: "etunc22@ku.edu.tr",
    role: "Bank client (tabular), API specification, independent-implementation client",
  },
  {
    name: "Hilal Aygül",
    email: "haygul22@ku.edu.tr",
    role: "Website, Grafana dashboards, end-of-run report",
  },
  {
    name: "Merve Köybaşı",
    email: "mkoybasi21@ku.edu.tr",
    role: "Telecom client (text), conformance and database schema",
  },
];

export const advisors = ["Prof. Mehmet Emre Gürsoy", "Prof. Barış Akgün"];

// Weekly progress notes, newest first. Add one entry per week until the end of the semester.
export const updates: { week: string; date: string; items: string[] }[] = [
  {
    week: "Week 9",
    date: "2026-12-15",
    items: [
      "New aggregation strategies: FedAdam, FedNova and FedMedian, compared with FedAvg and FedProx on both datasets, with and without label skew.",
      "Poisoning experiment: label-flip and sign-flip malicious clients. FedMedian is the only method that holds up against a strong attack with IID clients.",
      "Privacy comparison across strategies with clipping, noise and SecAgg+; FedMedian is refused when the privacy extension is on.",
      "Score tuning with logit adjustment replaces class weights; the comparison results were regenerated.",
      "Multi-VM cloud demo runbook and distributed demo configurations; the demo control panel lists every strategy.",
    ],
  },
  {
    week: "Week 8",
    date: "2026-12-04",
    items: [
      "Bank Marketing FedAvg/FedProx comparison re-run with all four clients and the corrected FedProx step; the label-skew analysis was rewritten.",
      "Non-conforming bank TaskSpec variants added for the conformance demo, each rejected by the gateway checker and the conformance CLI.",
      "Final model delivery tests added: formats, checksums, client verification, refused clients and unavailable runs.",
      "Results page now shows label-skew results for both datasets.",
    ],
  },
  {
    week: "Week 7",
    date: "2026-12-03",
    items: [
      "Fault-injection tests: slow and offline clients, dropouts, lost answers and retries, stale or duplicate updates, and a coordinator restart.",
      "FedProx fixed so the proximal term is applied as its own step after Adam. The SMS comparison was re-run; FedProx now matches FedAvg.",
      "Non-conforming SMS client variants added to the conformance tests; text baselines script added.",
      "Website: redesigned landing and team pages, a security and privacy section in the documentation, and a results page.",
    ],
  },
  {
    week: "Week 6",
    date: "2026-11-26",
    items: [
      "Privacy extension: update clipping, calibrated noise, and secure aggregation (SecAgg+) with dropout recovery. All optional and off by default.",
      "Optional mutual TLS between clients and the gateway.",
      "Run reports show the privacy settings of a run.",
    ],
  },
  {
    week: "Week 5",
    date: "2026-11-14",
    items: [
      "Bank Marketing client: task spec, federated hyperparameter tuning, centralized and local-only baselines, and a FedAvg vs. FedProx comparison.",
      "Independent-implementation client with incompatible variants; API specification v1.2.0 documents the client rules it found.",
      "SMS Spam client: tuned class weights, local client test baselines, and tests that reject incompatible clients.",
    ],
  },
  {
    week: "Week 4",
    date: "2026-11-05",
    items: [
      "Shared client runtime merged: polling, retries, pending-update persistence and final-model verification.",
      "SMS Spam task spec and evaluation added for the text client.",
      "IID stratified partitioning with readable summaries and reproducibility tests for both datasets.",
      "Full server stack runs in containers; a 3-round simulation completes and every client verifies the final model.",
    ],
  },
  {
    week: "Week 3",
    date: "2026-11-04",
    items: [
      "Aggregator, round orchestration and coordinator resume merged.",
      "Gateway with client tokens, HTTP transport and containerization (Caddy, PostgreSQL, Grafana).",
    ],
  },
  {
    week: "Week 2",
    date: "2026-10-27",
    items: [
      "Database schema and conformance manifest specification.",
      "Data preparation: Bank Marketing and SMS Spam downloads, preprocessing and partition scripts.",
    ],
  },
  {
    week: "Week 1",
    date: "2026-10-26",
    items: [
      "Scope and requirements document, repository structure, architecture and sequence diagrams.",
    ],
  },
];
