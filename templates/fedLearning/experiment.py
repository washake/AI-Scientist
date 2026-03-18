"""
Simple federated-learning-style experiment script for the AI Scientist template `fedLearning`.

This is intentionally lightweight: it simulates training by generating synthetic
metrics instead of running a full FL training loop. The important contract is:

- It accepts an argument `--out_dir` and writes results into that folder.
- It creates a `final_info.json` file in `out_dir` summarizing the run.

You can later replace the simulated metrics with a real FL implementation while
keeping the same interface.
"""

import argparse
import json
import os
import os.path as osp
import random
from typing import Dict


def simulate_federated_run(num_rounds: int = 50) -> Dict[str, Dict[str, float]]:
  """Generate simple synthetic metrics that roughly look like a training curve."""
  random.seed(42)
  # Start with higher loss, decay over rounds.
  train_losses = [1.0 * (0.97 ** r) + random.uniform(-0.02, 0.02) for r in range(num_rounds)]
  val_losses = [0.9 * (0.98 ** r) + random.uniform(-0.02, 0.02) for r in range(num_rounds)]
  # Simple accuracy that increases.
  accuracies = [0.5 + 0.5 * (1 - 0.97 ** r) + random.uniform(-0.02, 0.02) for r in range(num_rounds)]

  def summarize(xs):
    return {"means": float(sum(xs) / len(xs)), "stds": float((sum((x - sum(xs) / len(xs)) ** 2 for x in xs) / len(xs)) ** 0.5)}

  return {
      "train_loss": summarize(train_losses),
      "val_loss": summarize(val_losses),
      "accuracy": summarize(accuracies),
  }


def main():
  parser = argparse.ArgumentParser()
  parser.add_argument(
      "--out_dir",
      type=str,
      default="run_0",
      help="Directory to write results into (will be created if missing).",
  )
  args = parser.parse_args()

  out_dir = args.out_dir
  os.makedirs(out_dir, exist_ok=True)

  # Simulate a single federated learning run and save metrics.
  final_info = simulate_federated_run(num_rounds=50)
  with open(osp.join(out_dir, "final_info.json"), "w") as f:
    json.dump(final_info, f, indent=4)

  # Optionally, write a short text summary.
  summary_path = osp.join(out_dir, "summary.txt")
  with open(summary_path, "w") as f:
    f.write("Synthetic federated learning baseline run.\n")
    f.write(json.dumps(final_info, indent=2))


if __name__ == "__main__":
  main()

