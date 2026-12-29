"""How much can one malicious client hurt the global model under each aggregation strategy?

Each case is a federated run in local simulation mode in which one client (--attacker) behaves
honestly (`none`) or carries out an attack of cfl.simulation.attacks:

    label_flip      trains on flipped labels
    sign_flip_x<s>  sends the opposite of its local change, multiplied by s

Needs the IID partitions (partition_text.py / partition_tabular.py). Writes results.json,
summary.csv, report.md and curves.png into <out>/<task>/.

Usage (from the repository root):
    python backend/scripts/run_poisoning.py
    python backend/scripts/run_poisoning.py --strategies fedavg fedmedian --seeds 42 --rounds 5
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
from run_comparison import CONFIGS, REPO_ROOT, _federated, _make_label_skew, _override, _write

from cfl.coordinator.config import load_run_config
from cfl.simulation.attacks import Attack
from cfl.tasks.registry import get_task

PARTITIONS = ("iid", "label_skew")


def _attacks(scales: list[float]) -> dict[str, Attack | None]:
    cases: dict[str, Attack | None] = {"none": None, "label_flip": Attack("label_flip")}
    return cases | {f"sign_flip_x{s:g}": Attack("sign_flip", scale=s) for s in scales}


def _plot(out: Path, task: str, runs: dict, strategies: list[str], attacks: list[str]) -> None:
    """One panel per partition and attack, one line per strategy (mean over the seeds)."""
    fig, axes = plt.subplots(
        len(PARTITIONS), len(attacks), figsize=(3.2 * len(attacks), 6), sharex=True, sharey=True
    )
    for row, partition in zip(axes, PARTITIONS, strict=True):
        for ax, attack in zip(row, attacks, strict=True):
            for strategy in strategies:
                curves = [
                    [x["f1"] for x in r["rounds"]] for r in runs[f"{strategy}_{partition}_{attack}"]
                ]
                mean = [statistics.mean(v) for v in zip(*curves, strict=True)]
                ax.plot(range(1, len(mean) + 1), mean, label=strategy)
            ax.set_title(f"{partition}, {attack}", fontsize=9)
    axes[0][0].set_ylim(0, 1)
    axes[0][0].legend(fontsize=7)
    fig.suptitle(f"{task}: global F1 per round with one malicious client")
    fig.supxlabel("Round")
    fig.supylabel("F1 (held-out test set)")
    fig.tight_layout()
    fig.savefig(out / "curves.png", dpi=130)
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tasks", nargs="+", default=["text"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[42, 43, 44])
    parser.add_argument("--rounds", type=int, default=None, help="override rounds.num_rounds")
    parser.add_argument(
        "--strategies",
        nargs="+",
        choices=["fedavg", "fedprox", "fedadam", "fednova", "fedmedian"],
        default=["fedavg", "fedadam", "fednova", "fedmedian"],
    )
    parser.add_argument("--mu", type=float, default=0.01, help="FedProx mu")
    parser.add_argument("--server-lr", type=float, default=0.03, help="FedAdam server_lr")
    parser.add_argument(
        "--fednova-norm",
        choices=["arithmetic", "harmonic"],
        default=None,
        help="FedNova step_normalization mode",
    )
    parser.add_argument("--scales", nargs="+", type=float, default=[1.0, 5.0], help="sign_flip")
    parser.add_argument("--attacker", default="client_3", help="the client that attacks")
    parser.add_argument("--alpha", type=float, default=0.3, help="Dirichlet alpha of label skew")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "results" / "poisoning")
    args = parser.parse_args()

    attacks = _attacks(args.scales)
    for task_name in args.tasks:
        config = load_run_config(CONFIGS / f"sim_{task_name}.yaml")
        if args.rounds is not None:
            config = _override(config, rounds={"num_rounds": args.rounds})
        skewed = _make_label_skew(config, get_task(task_name), args.alpha)
        data_dirs = {"iid": config.task.data_dir, "label_skew": skewed}
        runs: dict[str, list[dict]] = defaultdict(list)
        for seed in args.seeds:
            for name in args.strategies:
                strategy = {"name": name, "mu": args.mu if name == "fedprox" else None}
                if name == "fedadam":
                    strategy["server_lr"] = args.server_lr
                if name == "fednova" and args.fednova_norm is not None:
                    strategy["step_normalization"] = args.fednova_norm
                for partition in PARTITIONS:
                    for attack_name, attack in attacks.items():
                        case = f"{name}_{partition}_{attack_name}"
                        print(f"{task_name} seed={seed} {case}", flush=True)
                        run = _override(
                            config,
                            run={"name": case, "seed": seed},
                            strategy=strategy,
                            task={"data_dir": data_dirs[partition], "partition": partition},
                        )
                        result = _federated(run, {args.attacker: attack} if attack else None)
                        runs[case].append({"seed": seed, **result})

        settings = {
            "seeds": args.seeds,
            "rounds": args.rounds,
            "strategies": args.strategies,
            "mu": args.mu,
            "server_lr": args.server_lr,
            "fednova_norm": args.fednova_norm,
            "scales": args.scales,
            "attacker": args.attacker,
            "alpha": args.alpha,
        }
        out = args.out / task_name
        _write(out, task_name, runs, settings)
        _plot(out, task_name, runs, args.strategies, list(attacks))
        print((out / "report.md").read_text())
    return 0


if __name__ == "__main__":
    sys.exit(main())
