"""
Simple federated-learning-style experiment script for the AI Scientist template `fedLearning`.

This is intentionally lightweight but **GPU-dependent**: it runs a small PyTorch
workload on CUDA to produce metrics that roughly look like a training curve.
The important contract is:

- It accepts an argument `--out_dir` and writes results into that folder.
- It creates a `final_info.json` file in `out_dir` summarizing the run.

You can later replace this with a real FL implementation while keeping the same interface.
"""

import argparse
import json
import os
import os.path as osp
import time
from typing import Dict, List

import torch


def _summarize(xs: List[float]) -> Dict[str, float]:
  mean = float(sum(xs) / max(1, len(xs)))
  var = float(sum((x - mean) ** 2 for x in xs) / max(1, len(xs)))
  return {"means": mean, "stds": var ** 0.5}


def run_gpu_federated_style(
  num_rounds: int = 50,
  batch_size: int = 4096,
  log_every: int = 10,
) -> Dict[str, Dict[str, float]]:
  """
  Run a small CUDA workload that resembles iterative training.

  We simulate FL rounds by repeatedly doing a forward/backward step on synthetic data.
  The goal is not realism but a stable, GPU-only baseline that produces a training curve.
  """
  if not torch.cuda.is_available():
    raise SystemExit(
      "This template is configured to require a CUDA GPU, but torch.cuda.is_available() is False. "
      "Please install a CUDA-enabled PyTorch and ensure an NVIDIA GPU is available."
    )

  device = torch.device("cuda:0")
  torch.manual_seed(42)
  torch.cuda.manual_seed_all(42)

  # Synthetic binary classification.
  d_in = 256
  x = torch.randn(batch_size, d_in, device=device, dtype=torch.float16)
  true_w = torch.randn(d_in, 1, device=device, dtype=torch.float16)
  y = (x @ true_w > 0).to(torch.float16)  # {0,1}

  # Simple linear model.
  w = torch.zeros(d_in, 1, device=device, dtype=torch.float16, requires_grad=True)
  b = torch.zeros(1, device=device, dtype=torch.float16, requires_grad=True)
  lr = 0.1

  train_losses: List[float] = []
  val_losses: List[float] = []
  accuracies: List[float] = []
  round_times_s: List[float] = []

  # Make validation set smaller.
  x_val = torch.randn(batch_size // 4, d_in, device=device, dtype=torch.float16)
  y_val = (x_val @ true_w > 0).to(torch.float16)

  # Warm up CUDA to reduce first-iteration timing noise.
  for _ in range(5):
    logits = x[:1024] @ w + b
    loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, y[:1024])
    loss.backward()
    with torch.no_grad():
      w -= lr * w.grad
      b -= lr * b.grad
      w.grad.zero_()
      b.grad.zero_()
  torch.cuda.synchronize()

  for r in range(num_rounds):
    t0 = time.time()

    logits = x @ w + b
    loss = torch.nn.functional.binary_cross_entropy_with_logits(logits, y)
    loss.backward()

    with torch.no_grad():
      w -= lr * w.grad
      b -= lr * b.grad
      w.grad.zero_()
      b.grad.zero_()

      # "Validation"
      val_logits = x_val @ w + b
      val_loss = torch.nn.functional.binary_cross_entropy_with_logits(val_logits, y_val)

      preds = (torch.sigmoid(val_logits) > 0.5).to(torch.float16)
      acc = (preds == y_val).float().mean()

    torch.cuda.synchronize()
    t1 = time.time()

    train_losses.append(float(loss.detach().cpu()))
    val_losses.append(float(val_loss.detach().cpu()))
    accuracies.append(float(acc.detach().cpu()))
    round_times_s.append(float(t1 - t0))

    if log_every > 0 and ((r + 1) % log_every == 0 or (r + 1) == num_rounds):
      print(
        f"[round {r+1:>3}/{num_rounds}] "
        f"train_loss={train_losses[-1]:.4f} "
        f"val_loss={val_losses[-1]:.4f} "
        f"val_acc={accuracies[-1]:.4f} "
        f"time={round_times_s[-1]:.3f}s",
        flush=True,
      )

  final_info = {
    "train_loss": _summarize(train_losses),
    "val_loss": _summarize(val_losses),
    "accuracy": _summarize(accuracies),
    "round_time_s": _summarize(round_times_s),
    "device": {"means": 0.0, "stds": 0.0},  # placeholder to keep json schema consistent (numeric stats)
  }
  per_round = {
    "curves": {
      "train_loss": train_losses,
      "val_loss": val_losses,
      "accuracy": accuracies,
      "round_time_s": round_times_s,
    }
  }
  final_info["_per_round"] = per_round
  return final_info


def main():
  parser = argparse.ArgumentParser()
  parser.add_argument(
      "--out_dir",
      type=str,
      default="run_0",
      help="Directory to write results into (will be created if missing).",
  )
  parser.add_argument(
      "--num_rounds",
      type=int,
      default=50,
      help="Number of simulated FL rounds (GPU steps).",
  )
  parser.add_argument(
      "--batch_size",
      type=int,
      default=4096,
      help="Batch size for synthetic workload (increase to use more GPU).",
  )
  parser.add_argument(
      "--log_every",
      type=int,
      default=10,
      help="Print progress every N rounds (0 disables).",
  )
  args = parser.parse_args()

  out_dir = args.out_dir
  os.makedirs(out_dir, exist_ok=True)

  # Run a small CUDA-dependent baseline and save metrics.
  print("Starting fedLearning baseline (GPU required).", flush=True)
  print(f"- out_dir: {out_dir}", flush=True)
  print(f"- num_rounds: {args.num_rounds}", flush=True)
  print(f"- batch_size: {args.batch_size}", flush=True)
  print(f"- cuda available: {torch.cuda.is_available()}", flush=True)
  if torch.cuda.is_available():
    print(f"- device: cuda:0 ({torch.cuda.get_device_name(0)})", flush=True)

  final_info = run_gpu_federated_style(
    num_rounds=args.num_rounds,
    batch_size=args.batch_size,
    log_every=args.log_every,
  )

  per_round = final_info.pop("_per_round", None)
  with open(osp.join(out_dir, "final_info.json"), "w") as f:
    json.dump(final_info, f, indent=4)
  if per_round is not None:
    with open(osp.join(out_dir, "per_round.json"), "w") as f:
      json.dump(per_round, f, indent=4)

  # Optionally, write a short text summary.
  summary_path = osp.join(out_dir, "summary.txt")
  with open(summary_path, "w") as f:
    f.write("Synthetic federated learning baseline run.\n")
    f.write(json.dumps(final_info, indent=2))
  print("Done. Wrote:", flush=True)
  print(f"- {osp.join(out_dir, 'final_info.json')}", flush=True)
  if per_round is not None:
    print(f"- {osp.join(out_dir, 'per_round.json')}", flush=True)
  print(f"- {summary_path}", flush=True)


if __name__ == "__main__":
  main()

