
"""Minimal plotting script for the `fedLearning` template.

It reads `run_*/final_info.json` (summary metrics) and, if present,
`run_*/per_round.json` (time series) and produces simple plots.

- Bar plots compare summary metrics across runs.
- Line plots show per-round curves when available.
"""

import json
import os
import os.path as osp
from typing import Dict, Any, Tuple

import matplotlib.pyplot as plt


def load_runs() -> Dict[str, Dict[str, Any]]:
  """Load runs from run_*/final_info.json and optional per_round.json."""
  runs: Dict[str, Dict[str, Any]] = {}
  for name in os.listdir("."):
    if name.startswith("run") and osp.isdir(name):
      final_path = osp.join(name, "final_info.json")
      per_round_path = osp.join(name, "per_round.json")
      if osp.exists(final_path):
        with open(final_path, "r") as f:
          runs[name] = {"final": json.load(f)}
        if osp.exists(per_round_path):
          with open(per_round_path, "r") as f:
            runs[name]["per_round"] = json.load(f)
  return runs


def _extract_summary_metric(run: Dict[str, Any], metric: str) -> float:
  v = run["final"].get(metric, None)
  if isinstance(v, dict) and "means" in v:
    return float(v["means"])
  return float("nan")


def _available_curve_metrics(runs: Dict[str, Dict[str, Any]]) -> Tuple[bool, list]:
  for r in runs.values():
    pr = r.get("per_round")
    if isinstance(pr, dict) and "curves" in pr and isinstance(pr["curves"], dict):
      return True, sorted(pr["curves"].keys())
  return False, []


def main():
  runs = load_runs()
  if not runs:
    print("No run_*/final_info.json files found, nothing to plot.")
    return

  run_names = sorted(runs.keys())

  # --- Summary bar plots ---
  metrics = sorted(next(iter(runs.values()))["final"].keys())
  for metric in metrics:
    plt.figure(figsize=(7, 4))
    values = [_extract_summary_metric(runs[r], metric) for r in run_names]
    plt.bar(run_names, values)
    plt.ylabel(metric)
    plt.title(f"{metric} (summary) across runs")
    plt.tight_layout()
    plt.savefig(f"summary_{metric}.png")
    plt.close()

  # --- Per-round line plots (if present) ---
  has_curves, curve_metrics = _available_curve_metrics(runs)
  if has_curves:
    for metric in curve_metrics:
      plt.figure(figsize=(7, 4))
      for rn in run_names:
        pr = runs[rn].get("per_round", {})
        curves = pr.get("curves", {}) if isinstance(pr, dict) else {}
        xs = curves.get(metric)
        if isinstance(xs, list) and xs:
          plt.plot(list(range(1, len(xs) + 1)), xs, label=rn)
      plt.xlabel("round")
      plt.ylabel(metric)
      plt.title(f"{metric} (per-round)")
      plt.legend()
      plt.tight_layout()
      plt.savefig(f"curve_{metric}.png")
      plt.close()

  print("Saved plots:")
  print("- Summary bar plots:", ", ".join([f"summary_{m}.png" for m in metrics]))
  if has_curves:
    print("- Per-round curves:", ", ".join([f"curve_{m}.png" for m in curve_metrics]))


if __name__ == "__main__":
  main()
