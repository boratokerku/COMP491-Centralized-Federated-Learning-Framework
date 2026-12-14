# Data

## Tabular dataset: UCI Bank Marketing

| Field | Value |
|---|---|
| Source | https://archive.ics.uci.edu/dataset/222/bank+marketing |
| License | CC BY 4.0 |
| Download date | 2026-10-26 |
| File used | `bank-additional-full.csv` from `bank-additional.zip` (`;` separated) |
| SHA-256 | `74adfc578bf77a7ff4bb1ba4a9f8709d9e3c6907342959c2c8416847e0afb4d8` |
| Local path | `data/tabular/raw/bank-additional-full.csv` (gitignored) |
| Dataset citation | Moro, S., Rita, P., & Cortez, P. (2014). Bank Marketing [Dataset]. UCI ML Repository. https://doi.org/10.24432/C5K306 |
| Paper | Moro, S., Cortez, P., Rita, P. (2014). *A Data-Driven Approach to Predict the Success of Bank Telemarketing.* Decision Support Systems 62:22–31. doi:10.1016/j.dss.2014.03.001 |

The UCI zip contains two versions:
- `bank.zip` → `bank-full.csv`: 45,211 rows, 16 features. These are the numbers shown on the UCI page.
- `bank-additional.zip` → `bank-additional-full.csv`: 41,188 rows, 20 features, including 5 socio-economic indicators. **We use this one.** It is the file analysed in the paper.

Download (from the repository root; the data is never committed):
```bash
python backend/scripts/download_bank_marketing.py
```
The script downloads the archive from UCI, verifies the SHA-256 of the archive and of the CSV, and saves only `bank-additional-full.csv` to `data/tabular/raw/`.

This is a placeholder. The dataset may later be swapped for the advisors' bank data.
To do that, add a new config under `backend/configs/datasets/`. The preprocessing code stays the same.

## EDA summary

Reproduce with: `python backend/scripts/eda_bank_marketing.py`

- **Samples:** 41,188. **Columns:** 21 (20 features + label `y`)
- **Types:** 10 numeric (5 int, 5 float) and 10 categorical
- **Missing values:** there are no NaNs, but categorical columns use the `"unknown"` token:

  | column | unknown |
  |---|---|
  | default | 8,597 |
  | education | 1,731 |
  | housing | 990 |
  | loan | 990 |
  | job | 330 |
  | marital | 80 |

  Decision: we keep `"unknown"` as its own category and do not impute it.
- **Label (`y`):** no 36,548 (88.7%) and yes 4,640 (11.3%). The classes are **imbalanced**,
  so we report F1/AUC rather than accuracy alone.
- **Categorical values:**
  - job (12): admin., blue-collar, technician, services, management, retired, entrepreneur, self-employed, housemaid, unemployed, student, unknown
  - marital (4): married, single, divorced, unknown
  - education (8): university.degree, high.school, basic.9y, professional.course, basic.4y, basic.6y, unknown, illiterate
  - default (3): no, unknown, yes (only 3 rows are "yes")
  - housing / loan (3): yes, no, unknown
  - contact (2): cellular, telephone
  - month (10): mar–dec (there are no jan or feb rows)
  - day_of_week (5): mon–fri
  - poutcome (3): nonexistent, failure, success

### Notes and decisions
- **`duration` is dropped.** Its value is only known after the call ends, so it leaks the label.
- **`pdays = 999`** means the client was not contacted before (about 96% of rows). It is treated as a sentinel: 999 is replaced by the mean and an extra column `pdays_is_sentinel` (0/1) is added.
- **Categories are fixed in the config.** In FL, every client must produce the same one-hot feature space,
  so encoders use the category lists written in the config instead of learning them from local data.

## Client partitions (proposal T1.4 / D1.5)

Reproduce with: `python backend/scripts/partition_tabular.py --num-clients 4 --seed 42`
(code: shared partitioner `backend/src/cfl/tasks/partition.py`, config wrapper `backend/src/cfl/tasks/tabular/partition.py`).

- The rows are shuffled with the seed first (the file is ordered by date).
- A **stratified 20% test set** is held out for experiments (server-side evaluation and baselines). It is never part of any client's data.
- The remaining 80% is split into **4 IID, label-stratified** client partitions.
- Each client partition is split again into **train (70%), val (10%) and test (20%)**, all stratified:
  - `train`: local training.
  - `val`: per-round federated evaluation of the received global model and local early stopping / tuning.
  - `test`: final per-client metrics; not used for any decision during training.
- Files are written to `data/tabular/partitions/bank_marketing/` (gitignored): `client_<i>/train.csv`, `client_<i>/val.csv`, `client_<i>/test.csv`, `test.csv` and `summary.json`.
- The same seed always produces the same partitions (covered by `backend/tests/test_tabular_partition.py`).
- The partitions hold raw rows. Pre-processing runs on each client, following `backend/configs/datasets/bank_marketing.yaml`.
- Each client folder is copied only to its own client machine and mounted into the client container. Raw data is never sent to the gateway or the coordinator.

| split | rows | positive (yes) | ratio |
|---|---|---|---|
| client_0 train / val / test | 5,766 / 824 / 1,648 | 649 / 93 / 186 | 0.1126 / 0.1129 / 0.1129 |
| client_1 train / val / test | 5,766 / 824 / 1,648 | 649 / 93 / 186 | 0.1126 / 0.1129 / 0.1129 |
| client_2 train / val / test | 5,765 / 824 / 1,648 | 649 / 93 / 186 | 0.1126 / 0.1129 / 0.1129 |
| client_3 train / val / test | 5,765 / 824 / 1,648 | 649 / 93 / 186 | 0.1126 / 0.1129 / 0.1129 |
| held-out test | 8,238 | 928 | 0.1126 |

A non-IID partition (label/feature skew) is optional (T7.2) and will be added later.

### Federated hyperparameter tuning (tabular)

Reproduce with `python backend/scripts/tune_tabular.py` (about 5 minutes on 6 workers). The
grid is the product of learning rate {0.001, 0.003, 0.01}, local epochs {1, 2}, batch size
{32, 64} and class weights {[1, 3], [1, 5], [1, 7.9]}: 36 settings, each run with seeds 42, 43
and 44 for 20 FedAvg rounds on the seed-42 IID partitions (108 runs). All 108 runs completed
and all four clients verified every final model. Because only 11.3% of the rows are "yes",
accuracy is not used; the metrics are F1, ROC-AUC and PR-AUC of the final global model on the
server's held-out test set. "Rounds to converge" is the first round after which every later
global F1 stays within 0.005 of the final F1 (20 means it was still moving at the end). Per
run and per setting records: `results/tabular_tuning/runs.csv`, `summary.csv`, `results.json`
(they also hold the mean client validation F1 and PR-AUC after local training, which agree
with the held-out ranking).

Effect of each hyperparameter, averaged over the other three (36 settings x 3 seeds):

| Hyperparameter | Value | F1 | ROC-AUC | PR-AUC | Rounds to converge |
|---|---|---:|---:|---:|---:|
| Learning rate | 0.001 | 0.513 | 0.807 | 0.479 | 17.1 |
| | 0.003 | 0.515 | 0.808 | 0.475 | 18.0 |
| | 0.01 | 0.511 | 0.805 | 0.467 | 18.3 |
| Local epochs | 1 | 0.510 | 0.808 | 0.477 | 18.3 |
| | 2 | 0.516 | 0.806 | 0.471 | 17.3 |
| Batch size | 32 | 0.514 | 0.806 | 0.472 | 17.9 |
| | 64 | 0.512 | 0.807 | 0.476 | 17.8 |
| Class weights | [1, 3] | 0.518 | 0.807 | 0.476 | 18.1 |
| | **[1, 5]** | **0.521** | 0.807 | 0.473 | **15.9** |
| | [1, 7.9] | 0.500 | 0.806 | 0.472 | 19.5 |

Selected and comparison settings (mean ± SD over three seeds):

| Setting | Learning rate | Epochs | Batch | Class weights | F1 | ROC-AUC | PR-AUC | Accuracy | Rounds to converge |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| Previous config | 0.001 | 1 | 64 | [1, 7.9] | 0.487 ± 0.006 | 0.807 ± 0.001 | 0.478 ± 0.002 | 0.847 | 20.0 |
| **Selected** | 0.003 | 1 | 64 | [1, 5] | **0.522 ± 0.004** | **0.810 ± 0.001** | 0.480 ± 0.005 | 0.873 | **14.0** |
| Same, 2 epochs | 0.001 | 2 | 64 | [1, 5] | 0.524 ± 0.003 | 0.806 ± 0.001 | 0.481 ± 0.003 | 0.875 | 14.7 |
| Best PR-AUC | 0.001 | 1 | 32 | [1, 3] | 0.514 ± 0.004 | 0.809 ± 0.000 | 0.482 ± 0.002 | 0.882 | 18.7 |
| Higher learning rate | 0.01 | 1 | 64 | [1, 5] | 0.517 ± 0.002 | 0.808 ± 0.001 | 0.474 ± 0.003 | 0.872 | 20.0 |

Decision: `learning_rate: 0.003`, `local_epochs: 1`, `batch_size: 64`,
`class_weights: [1.0, 5.0]` in `sim_tabular.yaml` and `demo_tabular.yaml`.

- **The class weight matters most.** The full weight ratio (7.9 = negatives / positives)
  over-predicts "yes": recall rises but precision and accuracy fall, so F1 drops by about 0.02
  to 0.035. A milder weight of 5 gives the best F1 and the fastest convergence.
- **The other three hardly matter.** ROC-AUC (0.805 to 0.811) and PR-AUC (0.47 to 0.48) differ
  by less than one standard deviation between the top settings, so the choice among them is a
  tie; a learning rate of 0.01 is the only clearly worse value (lower PR-AUC, noisier).
- **Why this one among the ties:** among the settings with the best F1 and ROC-AUC it
  converges earliest (14 rounds) and needs only one local epoch per round, which keeps a
  round short for the demo (`round_deadline_s` 90).
- **Compared with the previous config:** F1 +0.035, accuracy +0.026, converged 6 rounds
  earlier; ROC-AUC and PR-AUC are unchanged within noise.

Limitations: the metrics are measured on the held-out test set that is also used to rank the
settings, so the selected F1 is slightly optimistic and not an unbiased final test; the client
validation metrics point the same way. Every run reuses one partition (seed 42), and each
setting has three seeds. Treat differences below about 0.01 F1 as noise. The grid is a
coarse screen, not an exhaustive search (no weight decay, dropout, FedProx mu or more than two
local epochs).

### Tabular training baselines

Reproduce with `python backend/scripts/baselines_tabular.py` (about 30 seconds). Two baselines
use the tuned settings of `sim_tabular.yaml` and `BankTaskSpec`, with seeds 42, 43 and 44:
**centralized** trains one model on all four clients' training splits together, and
**local only** trains one model per client on that client's training split alone. Both train
for `num_rounds x local_epochs` = 20 epochs, so every row is seen as often as in a federated
run. Files (same layout as the text baselines): `results/tabular_baselines/tabular/results.json`,
`summary.csv`, `report.md`.

| Baseline | F1 | ROC-AUC | PR-AUC | Accuracy | Worst client F1 |
|---|---:|---:|---:|---:|---:|
| Centralized (held-out test) | 0.507 ± 0.006 | 0.797 ± 0.003 | 0.466 ± 0.007 | 0.865 ± 0.002 | n/a |
| Local only (held-out test, mean of 4 clients) | 0.446 ± 0.014 | 0.769 ± 0.007 | 0.410 ± 0.009 | 0.844 ± 0.009 | 0.422 |
| Local only (own client test, mean of 4 clients) | 0.431 ± 0.016 | 0.751 ± 0.005 | 0.383 ± 0.009 | 0.836 ± 0.012 | 0.402 |

Reading the table: pooling the data gives the best baseline, and a client that trains alone
loses about 0.06 F1 and 0.03 ROC-AUC against it. The held-out rows can be compared across
methods (including the federated runs); the "own client test" row shows each model on its own
client's distribution only and must not be pooled with the held-out rows. A client's test
split holds about 186 "yes" rows, so per-client numbers are noisy. The baselines reuse the
federated hyperparameters and were not tuned separately, so the federated model (final
held-out F1 0.52, ROC-AUC 0.81, see the tuning table above) is not below the centralized
baseline here; do not read that as federation beating pooled training.

### Tabular: FedAvg vs FedProx, centralized and local only

Reproduce with `python backend/scripts/run_comparison.py --tasks tabular` (about 10 minutes).
Seeds 42, 43 and 44, the tuned settings of `sim_tabular.yaml`, 20 rounds. FedAvg and FedProx
(mu 0.001, 0.01, 0.1) run on the IID partitions and on a label-skew partition (Dirichlet
split of the same rows, alpha 0.3, seed 42); centralized and local-only are the baselines of
the previous section (the numbers agree with `baselines_tabular.py`). Everything except the
last row is scored on the server's held-out test set. Files: `results/comparison/tabular/results.json`
(every run with the global metrics per round), `summary.csv` (mean and standard deviation over
the seeds), `report.md` and `curves.png` (global F1 per round with the two baselines as
horizontal lines); the files have the same layout as the text task's, so both modalities can
go into one table.

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---:|---:|---:|---:|
| FedAvg, IID | 0.522 ± 0.004 | 0.810 ± 0.001 | 0.480 ± 0.005 | 0.873 ± 0.003 |
| FedProx mu 0.001, IID | 0.523 ± 0.001 | 0.810 ± 0.001 | 0.481 ± 0.005 | 0.873 ± 0.002 |
| FedProx mu 0.01, IID | 0.521 ± 0.001 | 0.810 ± 0.001 | 0.483 ± 0.005 | 0.872 ± 0.002 |
| FedProx mu 0.1, IID | 0.521 ± 0.004 | 0.810 ± 0.001 | 0.481 ± 0.005 | 0.872 ± 0.003 |
| FedAvg, label skew | 0.183 ± 0.018 | 0.780 ± 0.005 | 0.429 ± 0.007 | 0.895 ± 0.001 |
| FedProx mu 0.001, label skew | 0.131 ± 0.040 | 0.782 ± 0.003 | 0.432 ± 0.006 | 0.893 ± 0.002 |
| FedProx mu 0.01, label skew | 0.098 ± 0.006 | 0.783 ± 0.002 | 0.430 ± 0.010 | 0.892 ± 0.000 |
| FedProx mu 0.1, label skew | 0.124 ± 0.004 | 0.784 ± 0.001 | 0.433 ± 0.005 | 0.893 ± 0.000 |
| Centralized | 0.507 ± 0.006 | 0.797 ± 0.003 | 0.466 ± 0.007 | 0.865 ± 0.002 |
| Local only (mean of 4 clients) | 0.446 ± 0.014 | 0.769 ± 0.007 | 0.410 ± 0.009 | 0.844 ± 0.009 |
| Local only, own client test | 0.431 ± 0.016 | 0.751 ± 0.005 | 0.383 ± 0.009 | 0.836 ± 0.012 |

- **IID:** FedAvg and FedProx at every mu are indistinguishable (F1 within 0.002, about one
  standard deviation). Federated training reaches at least the centralized baseline and clearly
  beats training alone (+0.08 F1, +0.04 ROC-AUC over local only); the baselines were not tuned
  separately.
- **Label skew:** F1 falls from 0.52 to between 0.10 and 0.18, while ROC-AUC (the ranking)
  drops by only about 0.03. The global model becomes far too cautious (FedAvg: recall 0.10,
  precision 0.75, against 0.62 and 0.45 on IID data), so accuracy stays near 0.89 although
  most "yes" customers are missed. The likely reason is the size of the clients: `client_3`
  holds 16,774 of the 23,062 training rows (73%) with only 0.6% "yes", so it dominates the
  sample-weighted average. FedProx does not help: its F1 is lower than FedAvg's and its
  ROC-AUC and PR-AUC gains (at most 0.004) are within the seed spread. Tuning the class
  weights and the decision threshold for skewed partitions is future work.

**Correction of earlier label-skew results.** Results produced before `max_num_samples` in
`sim_tabular.yaml` was raised from 10,000 to 25,000 showed label-skew F1 of about 0.25, recall
0.89 and a ROC-AUC gain for FedProx. With the old limit the coordinator rejected the update of
`client_3` (16,774 rows), so those runs trained on three of the four clients. A one-seed check
(seed 42, FedAvg) reproduces this: limit 10,000 gives 3 updates used, 1 rejected, F1 0.269,
recall 0.86; limit 25,000 gives 4 used, none rejected, F1 0.185, recall 0.11. The IID and
baseline numbers were not affected.
- Three seeds on one partition: differences below about 0.01 are noise.

### Tabular: FedAdam, FedNova and FedMedian

FedAdam's server learning rate was screened first on the tabular task, with the same seeds,
partitions, 20 rounds and values as on text (`results/fedadam_sweep/tabular/`):

```bash
python backend/scripts/run_comparison.py --tasks tabular --strategies fedadam \
    --server-lrs 0.001 0.003 0.01 0.03 0.1 --out results/fedadam_sweep
```

| mean | server_lr 0.001 | 0.003 | 0.01 | 0.03 | 0.1 |
|---|---:|---:|---:|---:|---:|
| F1, IID | 0.505 | 0.508 | 0.518 | 0.519 | 0.511 |
| F1, label skew | 0.007 | 0.060 | 0.159 | 0.191 | 0.096 |
| PR-AUC, IID | 0.455 | 0.469 | **0.478** | 0.471 | 0.466 |
| PR-AUC, label skew | 0.423 | 0.445 | **0.453** | 0.427 | 0.341 |

0.01 was chosen: it has the highest PR-AUC on both partitions and the same IID F1 as 0.03. Its
label-skew F1 is lower than at 0.03, by less than the spread over seeds. As on text, the choice
uses the held-out test set.

All strategies were then compared
(`python backend/scripts/run_comparison.py --tasks tabular --strategies fedavg fedprox fedadam
fednova fedmedian --server-lrs 0.01`). The FedAvg, FedProx and baseline rows are identical to
those of the previous section.

| Case | F1 | ROC-AUC | PR-AUC | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| FedAvg, IID | 0.522 ± 0.004 | 0.810 ± 0.001 | 0.480 ± 0.005 | 0.453 | 0.615 |
| FedAdam, IID | 0.518 ± 0.000 | 0.807 ± 0.000 | 0.478 ± 0.002 | 0.453 | 0.603 |
| FedNova, IID | 0.522 ± 0.004 | 0.810 ± 0.001 | 0.480 ± 0.005 | 0.453 | 0.615 |
| FedMedian, IID | 0.521 ± 0.005 | 0.810 ± 0.001 | 0.481 ± 0.005 | 0.450 | 0.620 |
| FedAvg, label skew | 0.183 ± 0.018 | 0.780 ± 0.005 | 0.429 ± 0.007 | 0.747 | 0.104 |
| FedAdam, label skew | 0.159 ± 0.065 | 0.789 ± 0.001 | 0.453 ± 0.003 | 0.794 | 0.089 |
| FedNova, label skew | 0.284 ± 0.016 | 0.788 ± 0.015 | 0.445 ± 0.025 | 0.508 | 0.420 |
| FedMedian, label skew | **0.374 ± 0.033** | 0.802 ± 0.001 | 0.469 ± 0.002 | 0.251 | 0.742 |

- **IID:** all strategies are within 0.004 F1 of each other. FedNova equals FedAvg, as expected
  with equal client sizes.
- **Label skew:** FedMedian is the best here, in F1 and in PR-AUC, the opposite of the text task.
  It still stays far below its IID result (0.374 against 0.521). Its gain in F1 comes with more
  false alarms: recall rises to 0.74 while precision falls to 0.25 and accuracy to 0.72.
- **Likely why:** `client_3` holds 73% of the training rows with only 0.6% "yes". In FedAvg it
  dominates the sample-weighted average, while the median ignores sample counts, so one large
  client cannot outweigh the others. This was not measured separately.
- **FedNova** is unstable here: with seed 43 recall is 0.89 and accuracy 0.45, with seeds 42 and
  44 recall is below 0.20 and accuracy 0.90.
- **So which strategy handles label skew best depends on the data:** FedAdam and FedNova on
  text, FedMedian on tabular. Both results come from one label-skew split each.

## Text dataset: UCI SMS Spam Collection

| Field | Value |
|---|---|
| Source | https://archive.ics.uci.edu/dataset/228/sms+spam+collection |
| License | CC BY 4.0 |
| Download date | 2026-11-04 |
| File used | `SMSSpamCollection` from `sms+spam+collection.zip` (one message per line: `<ham\|spam>\t<text>`, no header, no quoting) |
| SHA-256 (zip) | `1587ea43e58e82b14ff1f5425c88e17f8496bfcdb67a583dbff9eefaf9963ce3` |
| SHA-256 (file) | `7d039a24a6083ed9ef0f806ebad56bbb976e3aeb8de05669173bfdc4996c239d` |
| Local path | `data/text/raw/SMSSpamCollection` (gitignored) |
| Dataset citation | Almeida, T. & Hidalgo, J. (2011). SMS Spam Collection [Dataset]. UCI ML Repository. https://doi.org/10.24432/C5CC84 |

Download (from the repository root; the data is never committed):
```bash
python backend/scripts/download_sms_spam.py
```

- **Samples:** 5,574 messages; ham 4,827 (86.6%), spam 747 (13.4%). Longest message: 910 characters.
- **Duplicates removed:** 403 messages are exact copies of an earlier one (mostly spam templates); no text appears with both labels. Without de-duplication the same message could land in a client's train split and in a test split and inflate results. After de-duplication: **5,171 messages**, ham 4,518, spam 653 (12.6%).
- Pre-processing is the hashing tokenizer in `backend/src/cfl/tasks/text/tokenizer.py` (contract: `planning/examples/sms_spam_manifest.json`). Nothing is fitted on data, so no vocabulary has to be shared.

### Client partitions

Reproduce with: `python backend/scripts/partition_text.py --num-clients 4 --seed 42`
(code: `backend/src/cfl/tasks/text/data.py` and the shared partitioner `backend/src/cfl/tasks/partition.py`).

Same scheme as the tabular dataset, applied after de-duplication: stratified 20% held-out test set, the rest split into 4 IID label-stratified clients, each split into train (70%) / val (10%) / test (20%). Files go to `data/text/partitions/sms_spam/` (gitignored) as CSV with `label,text` columns.

| split | rows | positive (spam) | ratio |
|---|---|---|---|
| client_0 train / val / test | 723 / 104 / 207 | 91 / 13 / 26 | 0.1259 / 0.1250 / 0.1256 |
| client_1 train / val / test | 723 / 104 / 207 | 91 / 13 / 26 | 0.1259 / 0.1250 / 0.1256 |
| client_2 train / val / test | 723 / 104 / 207 | 92 / 13 / 26 | 0.1272 / 0.1250 / 0.1256 |
| client_3 train / val / test | 723 / 104 / 207 | 92 / 13 / 26 | 0.1272 / 0.1250 / 0.1256 |
| held-out test | 1,035 | 131 | 0.1266 |

The dataset is small: each client's val split holds only 13 spam messages, so per-client val metrics are noisy. Report per-client results with that in mind, and prefer the held-out test set for comparisons between runs.

### Initial federated text hyperparameter screen

Reproduce with `python backend/scripts/tune_text.py` (or, from `backend/`,
`python scripts/tune_text.py`). The script changes one setting at a time from the baseline,
uses the same seed-42 data partitions, and runs seeds 42, 43, and 44 for 20 rounds each.
It records final held-out F1, ROC-AUC, PR-AUC, accuracy, best round F1, and an F1 stability
round. Stability is the first round after which every remaining global F1 is within 0.005
of that run's final F1. Raw run records and aggregate results are in
`results/text_tuning/runs.csv`, `results/text_tuning/summary.csv`, and
`results/text_tuning/results.json`.

| Setting | Learning rate | Local epochs | Batch size | Class weights | Final F1 (mean ± SD) | ROC-AUC (mean ± SD) | PR-AUC (mean ± SD) | Accuracy (mean ± SD) | Stable round (mean) |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| Baseline | 0.010 | 1 | 64 | [1.0, 6.9] | 0.862 ± 0.010 | 0.988 ± 0.001 | 0.937 ± 0.015 | 0.963 ± 0.003 | 18.7 |
| Learning rate 0.005 | 0.005 | 1 | 64 | [1.0, 6.9] | 0.853 ± 0.012 | 0.988 ± 0.002 | 0.944 ± 0.010 | 0.960 ± 0.003 | 18.3 |
| Local epochs 2 | 0.010 | 2 | 64 | [1.0, 6.9] | 0.865 ± 0.012 | 0.986 ± 0.001 | 0.908 ± 0.020 | 0.964 ± 0.003 | 14.0 |
| Batch size 32 | 0.010 | 1 | 32 | [1.0, 6.9] | 0.863 ± 0.004 | 0.986 ± 0.001 | 0.924 ± 0.008 | 0.963 ± 0.002 | 20.0 |
| Spam weight 5.0 | 0.010 | 1 | 64 | [1.0, 5.0] | **0.868 ± 0.011** | 0.988 ± 0.001 | 0.940 ± 0.015 | **0.965 ± 0.003** | 17.0 |

All 15 runs completed all 20 rounds and all four clients verified the final model. The
weight-5 setting had the highest mean final F1 and accuracy in this small screen, so it is
the provisional candidate in `sim_text.yaml` and `demo_text.yaml`. This is exploratory:
each setting has only three seeds and all runs reuse one fixed partition. Because these
metrics use the held-out test set, the comparison should not be treated as an unbiased final
test after selecting a setting. Re-evaluate the selected configuration on a fresh test set
or use validation metrics for future tuning; report the test-set reuse as a limitation.

### SMS training baselines

Run just the baselines, without repeating the federated runs, from the repository root with
`python backend/scripts/baselines_text.py` (trained with `SmsTaskSpec`, the same layout as
`baselines_tabular.py`; `python backend/scripts/run_comparison.py --tasks text --baselines-only
--out results/text_baselines` gives identical numbers).
It reports two local-training baselines against the server's
held-out test set: one centralized model trained
on the concatenated client training splits, and one local model per client trained only on that
client's training split. It also evaluates each local model on that same client's private test
split. The `local_only_client_test` case in `results/text_baselines/text/results.json` contains
the mean metrics across clients plus each client's individual metrics; the report and CSV include the mean,
standard deviation across seeds, and worst/best client F1. The two local-only test
views answer different questions: held-out test scores are directly comparable across methods,
while client-test scores show performance on each client's own distribution. Client test scores
must not be pooled with the server held-out scores or interpreted as an additional independent
test set.

### Text: FedAvg vs FedProx, centralized and local only

Reproduce with `python backend/scripts/run_comparison.py --tasks text` (about 2 minutes).
Seeds 42, 43 and 44, the settings of `sim_text.yaml` (class weights [1.0, 5.0]), 20 rounds.
FedAvg and FedProx (mu 0.001, 0.01, 0.1) run on the IID partitions and on a label-skew
partition (Dirichlet split of the same rows, alpha 0.3, seed 42); centralized and local-only
are the baselines of the previous section. Everything except the last row is scored on the
server's held-out test set. Files: `results/comparison/text/results.json`, `summary.csv`,
`report.md` and `curves.png`, in the same layout as the tabular task's.

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---:|---:|---:|---:|
| FedAvg, IID | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 |
| FedProx mu 0.001, IID | 0.865 ± 0.009 | 0.988 ± 0.002 | 0.940 ± 0.016 | 0.964 ± 0.002 |
| FedProx mu 0.01, IID | 0.865 ± 0.008 | 0.989 ± 0.001 | 0.942 ± 0.012 | 0.964 ± 0.002 |
| FedProx mu 0.1, IID | 0.869 ± 0.007 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.002 |
| FedAvg, label skew | 0.745 ± 0.047 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.008 |
| FedProx mu 0.001, label skew | 0.743 ± 0.050 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.009 |
| FedProx mu 0.01, label skew | 0.745 ± 0.042 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.008 |
| FedProx mu 0.1, label skew | 0.745 ± 0.037 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.007 |
| Centralized | 0.854 ± 0.011 | 0.985 ± 0.002 | 0.924 ± 0.024 | 0.961 ± 0.003 |
| Local only (mean of 4 clients) | 0.769 ± 0.030 | 0.969 ± 0.006 | 0.837 ± 0.043 | 0.935 ± 0.007 |
| Local only, own client test | 0.752 ± 0.011 | 0.972 ± 0.000 | 0.833 ± 0.030 | 0.929 ± 0.006 |

- **IID:** FedAvg and FedProx at every mu are indistinguishable (F1 within 0.004, below one
  standard deviation). Federated training is at least as good as the centralized baseline
  (F1 0.868 vs 0.854; the baselines were not tuned separately) and clearly better than
  training alone (+0.10 F1, +0.10 PR-AUC over local only).
- **Label skew:** F1 drops from 0.87 to about 0.745 for all methods, while ROC-AUC stays at
  0.978. Unlike the tabular task, the model becomes too cautious rather than too eager: recall
  falls from 0.92 to 0.65 at an unchanged precision of about 0.88, so mostly spam is missed.
  Federated training on skewed clients is still close to local-only training on IID clients
  and far above it in ranking (PR-AUC 0.883 vs 0.837). FedProx does not change the result at
  these mu: with Adam and 20 rounds of one local epoch, local models do not drift far enough
  from the global model for the proximal step to matter.
- Three seeds on one partition: differences below about 0.01 F1 are noise.

**FedProx implementation note.** An earlier version of these results showed FedProx far below
FedAvg on text (F1 0.82 at mu 0.01 and 0.68 at mu 0.1 on IID data, 0.08 at mu 0.1 under label
skew). That was an implementation effect, not FedProx itself: the proximal term was added to
the loss and therefore went through Adam, which rescales every gradient per parameter. Rows of
the 16,384 x 64 embedding that a batch does not use then had only the tiny proximal gradient,
which Adam turned into full-size steps. A one-seed check (seed 42, IID) isolated the cause by
changing only how the term is applied:

| F1 | mu 0.001 | mu 0.01 | mu 0.1 | mu 1.0 |
|---|---:|---:|---:|---:|
| Term in the loss, through Adam (old) | 0.873 | 0.838 | 0.723 | 0.474 |
| Separate step after Adam (current) | 0.866 | 0.869 | 0.872 | 0.869 |

FedAvg on the same seed: 0.872. The same check on the tabular task moved F1 by at most 0.02,
since its small dense model updates every parameter in every batch. Local training now applies
the term as its own step, `w ← w − learning_rate · mu · (w − w_global)`, after each Adam step
(`cfl.core.strategy.proximal_step`, used by `cfl.simulation.trainer`, the tabular TaskSpec and
the independent client; `planning/api-spec.md`, section 7). `backend/tests/test_text_spec.py`
checks that a tiny mu stays close to FedAvg, which failed with the old implementation.

### Text: FedAdam

FedAdam (Reddi et al., 2021; `cfl.core.strategy.FedAdam`) leaves client training as in FedAvg
and replaces the server's average with one Adam step on the averaged update, with
beta1 0.9, beta2 0.99 and tau 1e-3. Its server learning rate has to be chosen, so it was screened
first with the same seeds, partitions and 20 rounds as above:

```bash
python backend/scripts/run_comparison.py --tasks text --strategies fedadam \
    --server-lrs 0.001 0.003 0.01 0.03 0.1 --out results/fedadam_sweep
```

| F1 (mean ± SD) | server_lr 0.001 | 0.003 | 0.01 | 0.03 | 0.1 |
|---|---:|---:|---:|---:|---:|
| IID | 0.466 ± 0.145 | 0.766 ± 0.042 | 0.836 ± 0.017 | **0.868 ± 0.016** | 0.859 ± 0.007 |
| Label skew | 0.034 ± 0.060 | 0.010 ± 0.017 | 0.394 ± 0.092 | **0.828 ± 0.005** | 0.846 ± 0.005 |

Below 0.01 the server steps are too small to train the model in 20 rounds. At 0.1 the F1 under
label skew is slightly higher, but ROC-AUC (0.952) and PR-AUC (0.814) drop below every other
federated case, so 0.03 was chosen. Files: `results/fedadam_sweep/text/`. Like the client
tuning above, the choice uses the held-out test set, which is a limitation.

FedAdam with server_lr 0.03 was then added to the comparison of the previous section
(`python backend/scripts/run_comparison.py --tasks text --strategies fedavg fedprox fedadam
--server-lrs 0.03`). The FedAvg, FedProx and baseline rows reproduced the table above exactly.

| Case | F1 | ROC-AUC | PR-AUC | Accuracy | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| FedAvg, IID | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 | 0.820 | 0.924 |
| FedAdam, IID | 0.868 ± 0.016 | 0.985 ± 0.001 | 0.906 ± 0.012 | 0.967 ± 0.005 | 0.868 | 0.868 |
| FedAvg, label skew | 0.745 ± 0.047 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.008 | 0.885 | 0.646 |
| FedAdam, label skew | **0.828 ± 0.005** | 0.981 ± 0.002 | 0.895 ± 0.017 | 0.958 ± 0.001 | 0.871 | 0.789 |
| Centralized | 0.854 ± 0.011 | 0.985 ± 0.002 | 0.924 ± 0.024 | 0.961 ± 0.003 | 0.820 | 0.891 |

Mean F1 of the global model every second round:

| Round | 1 | 3 | 5 | 7 | 9 | 11 | 13 | 15 | 17 | 19 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FedAvg, label skew | 0.00 | 0.08 | 0.26 | 0.39 | 0.49 | 0.57 | 0.65 | 0.69 | 0.71 | 0.74 |
| FedAdam, label skew | 0.08 | 0.00 | 0.02 | 0.12 | 0.31 | 0.56 | 0.76 | 0.82 | 0.83 | 0.82 |

- **IID:** FedAdam reaches the same F1 as FedAvg (0.868) with a different balance: higher
  precision, lower recall, and a lower PR-AUC (0.906 vs 0.940).
- **Label skew:** FedAdam is the only method so far that closes most of the gap to IID training:
  F1 0.828 against 0.745 for FedAvg and every FedProx mu, close to centralized (0.854), with a
  far smaller spread over seeds (± 0.005 vs ± 0.047). The gain is recall (0.65 to 0.79) at about
  the same precision, i.e. fewer missed spam messages.
- **Why:** under label skew the averaged update points the same way round after round but is
  small, so FedAvg is still climbing at round 20. FedAdam's momentum and per-parameter scaling
  take larger steps in that direction and level off by round 15. It is slower in the first rounds
  (m and v start at zero). With more rounds FedAvg may narrow the gap; these runs use 20 rounds
  for every method.
- FedAdam keeps its server state (m, v) next to every global model version, so a coordinator
  restart gives the same result (`backend/tests/test_fedadam.py`).

### Text: FedAdam with the privacy extension

With `privacy.enabled` the server only sees the sum of the clients' clipped, noised and
trust-weighted deltas (unmasked with SecAgg+). FedAvg adds that sum to the global model;
FedAdam now uses it as its pseudo-gradient (`FedAdam.apply_delta_with_state`), so the privacy
pipeline on the clients is unchanged. Settings as in `sim_text_privacy.yaml`: clip norm 2.0,
base noise std 0.005, SecAgg+ on; 3 seeds, 20 rounds, the partitions above.

```bash
python backend/scripts/run_comparison.py --tasks text --strategies fedavg fedadam \
    --server-lrs 0.01 0.03 0.1 --privacy-mode both --out results/fedadam_privacy
```

| F1 (mean ± SD) | IID, off | IID, on | Label skew, off | Label skew, on |
|---|---:|---:|---:|---:|
| FedAvg | 0.868 ± 0.011 | 0.695 ± 0.057 | 0.745 ± 0.047 | 0.032 ± 0.056 |
| FedAdam, server_lr 0.01 | 0.836 ± 0.017 | 0.831 ± 0.039 | 0.394 ± 0.092 | 0.035 ± 0.031 |
| FedAdam, server_lr 0.03 | 0.868 ± 0.016 | **0.885 ± 0.006** | 0.828 ± 0.005 | 0.710 ± 0.040 |
| FedAdam, server_lr 0.1 | 0.859 ± 0.007 | 0.884 ± 0.011 | 0.846 ± 0.005 | **0.829 ± 0.018** |

"off"/"on" is the privacy extension (clipping, local DP noise, SecAgg+, dynamic trust weights).
Centralized: 0.854; local only: 0.769. Full metrics: `results/fedadam_privacy/text/`.

Mean F1 every second round, privacy on:

| Round | 1 | 3 | 5 | 7 | 9 | 11 | 13 | 15 | 17 | 19 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FedAvg, IID | 0.16 | 0.19 | 0.29 | 0.44 | 0.58 | 0.63 | 0.65 | 0.66 | 0.68 | 0.69 |
| FedAdam 0.03, IID | 0.16 | 0.36 | 0.70 | 0.80 | 0.83 | 0.85 | 0.84 | 0.84 | 0.86 | 0.88 |
| FedAvg, label skew | 0.15 | 0.13 | 0.15 | 0.11 | 0.07 | 0.05 | 0.03 | 0.03 | 0.03 | 0.03 |
| FedAdam 0.1, label skew | 0.08 | 0.00 | 0.00 | 0.34 | 0.71 | 0.76 | 0.80 | 0.81 | 0.82 | 0.83 |

- **FedAvg pays for privacy:** F1 drops from 0.868 to 0.695 on IID data, and under label skew
  the model collapses to predicting ham for almost every message (F1 0.032, recall 0.02).
- **FedAdam removes most of that cost:** with privacy on it keeps F1 0.885 on IID data (as
  without privacy; the difference to 0.868 is about one standard deviation) and 0.829 under
  label skew (server_lr 0.1), close to centralized training on all data (0.854).
- **Why:** clipping the update of a ~1M-parameter model to norm 2.0 makes every parameter's
  step tiny, and the DP noise is of similar size. FedAvg applies that small, noisy sum as it is,
  so it learns slowly and, under label skew, drifts. FedAdam's momentum averages the noise over
  rounds, and dividing by sqrt(v) restores a useful step size per parameter.
- **Privacy is not weakened:** the server's Adam step only post-processes the noised,
  clipped, securely aggregated sum, which the server already sees; clients run the same
  clipping, noise and masking as with FedAvg.
- **server_lr:** with privacy the best value is higher than without (0.1 vs 0.03 under label
  skew), because the summed update is smaller. At 0.01 FedAdam is no better than FedAvg under
  label skew. As before, the value was chosen on the held-out test set.
- These are simulation runs: round time and traffic of the privacy extension (about 3x and
  +45% in the distributed demo) are not measured here and are the same for both strategies.

### Text: FedNova

FedNova (Wang et al., 2020; `cfl.core.strategy.FedNova`) also leaves client training as in
FedAvg. The server divides each client's update by its number of local steps,
tau_i = local_epochs x ceil(n_i / batch_size), averages these normalized updates with the sample
weights p_i and rescales the result by tau_eff = sum(p_i x tau_i). It has no setting to tune.
It is not available with the privacy extension, because the server then sees only the sum of
the client updates and cannot divide each one by its own step count.

FedNova was added to the comparison above
(`python backend/scripts/run_comparison.py --tasks text --strategies fedavg fedprox fedadam
fednova --server-lrs 0.03`). Every earlier row reproduced exactly.

| Case | F1 | ROC-AUC | PR-AUC | Accuracy | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| FedAvg, IID | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 | 0.820 | 0.924 |
| FedNova, IID | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 | 0.820 | 0.924 |
| FedAvg, label skew | 0.745 ± 0.047 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.008 | 0.885 | 0.646 |
| FedAdam, label skew | 0.828 ± 0.005 | 0.981 ± 0.002 | 0.895 ± 0.017 | 0.958 ± 0.001 | 0.871 | 0.789 |
| FedNova, label skew | 0.823 ± 0.023 | 0.983 ± 0.004 | **0.912 ± 0.021** | 0.958 ± 0.006 | 0.894 | 0.763 |
| Centralized | 0.854 ± 0.011 | 0.985 ± 0.002 | 0.924 ± 0.024 | 0.961 ± 0.003 | 0.820 | 0.891 |

Mean F1 of the global model every second round:

| Round | 1 | 3 | 5 | 7 | 9 | 11 | 13 | 15 | 17 | 19 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FedAvg, label skew | 0.00 | 0.08 | 0.26 | 0.39 | 0.49 | 0.57 | 0.65 | 0.69 | 0.71 | 0.74 |
| FedAdam, label skew | 0.08 | 0.00 | 0.02 | 0.12 | 0.31 | 0.56 | 0.76 | 0.82 | 0.83 | 0.82 |
| FedNova, label skew | 0.00 | 0.10 | 0.33 | 0.51 | 0.61 | 0.71 | 0.78 | 0.81 | 0.82 | 0.82 |

Label-skew clients (batch size 64, one local epoch):

| Client | Training rows | Spam share | Local steps | FedAvg weight p_i | FedNova weight p_i x tau_eff / tau_i |
|---|---:|---:|---:|---:|---:|
| client_0 | 543 | 0.619 | 9 | 0.188 | 0.302 |
| client_1 | 897 | 0.000 | 15 | 0.310 | 0.299 |
| client_2 | 295 | 0.000 | 5 | 0.102 | 0.295 |
| client_3 | 1,156 | 0.024 | 19 | 0.400 | 0.304 |

- **IID:** the four IID clients have the same number of rows, so they run the same number of
  steps and FedNova gives exactly the FedAvg model, as it should.
- **Label skew:** FedNova raises F1 from 0.745 to 0.823 without any tuning, about as much as
  FedAdam (0.828), and has the highest PR-AUC of all federated label-skew cases (0.912, close to
  centralized 0.924). The gain is again recall (0.65 to 0.76) at the same precision.
- **Why:** almost all spam sits on client_0, a small client. In FedAvg it gets weight 0.19, and
  its update is also short (9 steps against 19 for client_3, which is 98% ham), so the global
  model leans toward predicting ham. FedNova divides each update by its step count; since steps
  grow with the number of rows, every client ends up with weight of about 0.30 per update, and the
  spam client is no longer drowned out. FedNova also rises steadily from the first rounds, while
  FedAdam starts slower (its m and v start at zero).
- **Compared with FedAdam:** similar F1; FedNova has the higher PR-AUC and needs no server
  learning rate, FedAdam has the smaller spread over seeds (± 0.005 vs ± 0.023) and also works
  with the privacy extension.
- These are 4 clients and one label-skew split (Dirichlet alpha 0.3); the effect depends on how
  different the client sizes are.

### Text: FedNova with the privacy extension

With privacy on the server only sees the sum of the client deltas, so FedNova's division by
each client's step count moves to the clients: after clipping and DP noise, each client divides
its delta by tau_i (`normalize_delta_by_steps` in the round config,
`cfl.core.privacy.normalize_by_local_steps`), then applies its trust weight alpha_i. The server
unmasks the sum and multiplies it by tau_eff = sum(alpha_i x tau_i), computed from the reported
sample counts it already sees. The trust weights take the place of the sample shares p_i, as
they do for FedAvg with privacy. The division happens after the noise, so the privacy guarantee
is unchanged (post-processing). Without clipping and noise this path gives exactly the FedNova
model (`backend/tests/test_fednova.py`).

```bash
python backend/scripts/run_comparison.py --tasks text --strategies fedavg fednova \
    --privacy-mode both --out results/fednova_privacy
```

Same settings as the FedAdam privacy runs (clip 2.0, base noise 0.005, SecAgg+, 3 seeds,
20 rounds); the FedAvg rows reproduced them exactly. FedAdam rows from the previous section.

| F1 (mean ± SD) | IID, privacy off | IID, privacy on | Label skew, off | Label skew, on |
|---|---:|---:|---:|---:|
| FedAvg | 0.868 ± 0.011 | 0.695 ± 0.057 | 0.745 ± 0.047 | 0.032 ± 0.056 |
| FedNova | 0.868 ± 0.011 | 0.695 ± 0.057 | 0.823 ± 0.023 | 0.085 ± 0.122 |
| FedAdam, server_lr 0.03 | 0.868 ± 0.016 | 0.885 ± 0.006 | 0.828 ± 0.005 | 0.710 ± 0.040 |
| FedAdam, server_lr 0.1 | 0.859 ± 0.007 | 0.884 ± 0.011 | 0.846 ± 0.005 | 0.829 ± 0.018 |

PR-AUC with privacy on, label skew: FedAvg 0.494, FedNova 0.538, FedAdam (0.1) 0.870.
Full metrics: `results/fednova_privacy/text/`.

- **IID:** equal step counts, so tau_eff / tau_i = 1 and FedNova is FedAvg, with or without
  privacy.
- **Label skew:** FedNova does not prevent the collapse under privacy (F1 0.085 against 0.032
  for FedAvg); the model still predicts almost only ham.
- **Why:** FedNova corrects *which direction* the clients pull the model (a client that runs more
  steps should not count more), not *how far* the model moves. With privacy on, clipping already
  cuts every client's delta to the same norm (2.0 over about a million parameters), whatever its
  number of steps, so the imbalance FedNova removes is mostly gone, and the dividing by tau_i then
  favours the smallest clients. What breaks FedAvg here is the step size: the clipped, noised
  sum is too small to train the model in 20 rounds. FedAdam fixes that with momentum and
  per-parameter scaling, FedNova does not.
- **Conclusion for the three strategies:** without privacy, FedNova and FedAdam both close most
  of the label-skew gap (0.823 and 0.828 vs 0.745), FedNova without a setting to tune. With
  privacy, only FedAdam keeps a useful model (0.829 at server_lr 0.1).

### Text: FedMedian

FedMedian (Yin et al., 2018; `cfl.core.strategy.FedMedian`) leaves client training as in FedAvg
and replaces the server's average with the median of every parameter over the clients. With four
clients that is the mean of the two middle values. Sample counts are not used as weights and
there is no setting to tune. It cannot be combined with the privacy extension, because the server
then only adds up the clients' deltas.

FedMedian was added to the comparison above
(`python backend/scripts/run_comparison.py --tasks text --strategies fedavg fedprox fedadam
fednova fedmedian --server-lrs 0.03`). The earlier rows reproduced the tables above.

| Case | F1 | ROC-AUC | PR-AUC | Accuracy | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|
| FedAvg, IID | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 | 0.820 | 0.924 |
| FedMedian, IID | 0.862 ± 0.020 | 0.988 ± 0.001 | 0.944 ± 0.008 | 0.962 ± 0.006 | 0.797 | 0.939 |
| FedAvg, label skew | 0.745 ± 0.047 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.008 | 0.885 | 0.646 |
| FedMedian, label skew | 0.493 ± 0.091 | 0.963 ± 0.008 | 0.784 ± 0.069 | 0.910 ± 0.014 | 0.837 | 0.351 |

Mean F1 of the global model every second round:

| Round | 1 | 3 | 5 | 7 | 9 | 11 | 13 | 15 | 17 | 19 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| FedAvg, IID | 0.25 | 0.78 | 0.82 | 0.86 | 0.87 | 0.87 | 0.87 | 0.87 | 0.87 | 0.86 |
| FedMedian, IID | 0.27 | 0.77 | 0.83 | 0.85 | 0.86 | 0.85 | 0.86 | 0.85 | 0.86 | 0.85 |
| FedAvg, label skew | 0.00 | 0.08 | 0.26 | 0.39 | 0.49 | 0.57 | 0.65 | 0.69 | 0.71 | 0.74 |
| FedMedian, label skew | 0.00 | 0.01 | 0.15 | 0.24 | 0.29 | 0.38 | 0.41 | 0.47 | 0.46 | 0.51 |

- **IID:** FedMedian is about as good as FedAvg (F1 0.862 against 0.868, less than the spread over
  seeds). When the clients have similar data, the median and the average of their parameters are
  close, so taking the median costs little.
- **Label skew:** FedMedian is clearly worse (F1 0.493 against 0.745). Precision stays high but
  recall falls to 0.35: the model misses about two thirds of the spam. It is still rising at
  round 20.
- **Likely why:** client_0 holds most of the spam (see the label-skew client table above), and two
  clients have none. The median drops the highest and the lowest value of every parameter, so
  what only client_0 has learned is often the value that is dropped. This was not measured
  directly.
- **Trade-off:** the property that lets the median ignore a bad client also lets it ignore an
  honest client whose data differs from the others. These runs have no bad client, so they show
  only the cost; `backend/tests/test_fedmedian.py` checks the protection on the aggregation step.

### Text: one malicious client

`cfl.simulation.attacks` turns one simulated client into an attacker. `label_flip` trains on
flipped labels. `sign_flip` trains honestly and uploads `w_global - scale * (w_local -
w_global)`. Both send updates in the normal format, so the server has no format error to reject
them by. Each strategy was run with no attacker and with `client_3` attacking (1 of 4 clients),
with the same seeds, partitions and 20 rounds as above:

```bash
python backend/scripts/run_poisoning.py
```

F1 on the held-out test set, mean of 3 seeds (all metrics: `results/poisoning/text/`):

| IID | no attacker | label flip | sign flip x1 | sign flip x5 |
|---|---:|---:|---:|---:|
| FedAvg | 0.868 | 0.751 | 0.673 | 0.064 |
| FedAdam | 0.868 | 0.645 | 0.669 | 0.131 |
| FedNova | 0.868 | 0.751 | 0.673 | 0.064 |
| FedMedian | 0.862 | **0.841** | **0.821** | **0.813** |

| Label skew | no attacker | label flip | sign flip x1 | sign flip x5 |
|---|---:|---:|---:|---:|
| FedAvg | 0.745 | 0.289 | 0.194 | 0.225 |
| FedAdam | 0.828 | 0.400 | 0.215 | 0.225 |
| FedNova | 0.823 | 0.614 | 0.237 | 0.225 |
| FedMedian | 0.493 | 0.757 | 0.076 | 0.190 |

A model that predicts spam for every message scores F1 0.225 on this test set, so values around
or below 0.23 mean the model is useless.

- **IID:** FedMedian is the only strategy that holds up. It loses at most 0.05 F1 to any of the
  three attacks, while FedAvg, FedAdam and FedNova lose between 0.12 and 0.80. It costs almost
  nothing without an attacker (0.862 against 0.868).
- **FedNova and FedAvg** give the same numbers under IID, as expected: the clients have equal
  sizes, and the attacker reports the same number of steps as the others.
- **Label skew, sign flip:** no strategy survives. The median protects only when the honest
  clients roughly agree. Here they differ so much that the middle values are not a reliable
  model either.
- **Label skew, label flip:** FedMedian scores higher with the attacker (0.757) than without it
  (0.493). This is not a sign that the attack helps in general. `client_3` holds almost only ham,
  so flipping its labels makes it send "spam" signal, which probably offsets the median's lean
  toward ham seen above. This was not measured directly.
- **Server checks:** the aggregator's per-update sanity check does not stop these attacks. In a
  FedAvg check with seed 42 it accepted all 80 updates of each run, except under label skew with
  sign flip x5, where it rejected 11 and the model was still useless.
- **Limits:** one attacker, always `client_3`, out of four clients, one label-skew split, and no
  privacy extension. Under label skew `client_3` is also the largest client (1,156 rows), so it
  has the largest weight in FedAvg.
