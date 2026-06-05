"""
Post-training evaluation + per-label threshold tuning.

Steps:
  1. Load best checkpoint from outputs/best_model/best.pt
  2. Sweep thresholds on the val set → pick per-label optimal threshold
  3. Report full metrics on the test set using those thresholds
  4. Save per-label thresholds to outputs/thresholds.json

Usage:
    .venv/bin/python -m src.evaluate
    .venv/bin/python -m src.evaluate --config configs/config.yaml
"""

import argparse
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import yaml
from sklearn.metrics import (
    classification_report,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from tqdm import tqdm

from src.dataset import BiasDataset, LABELS
from src.model import build_model, get_device, load_checkpoint, load_tokenizer
from torch.utils.data import DataLoader

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


# ─── Inference pass (collect raw probabilities) ───────────────────────────────

def collect_probs(
    model:     torch.nn.Module,
    loader:    DataLoader,
    device:    torch.device,
) -> tuple[np.ndarray, np.ndarray]:
    """Returns (probs, truths) both shape (N, num_labels)."""
    model.eval()
    all_probs, all_truths = [], []

    with torch.no_grad():
        for batch in tqdm(loader, desc="  inference", leave=False):
            logits = model(
                batch["input_ids"].to(device),
                batch["attention_mask"].to(device),
            )
            all_probs.append(torch.sigmoid(logits).cpu().float().numpy())
            all_truths.append(batch["labels"].cpu().float().numpy())

    return np.vstack(all_probs), np.vstack(all_truths)


# ─── Threshold tuning on val set ─────────────────────────────────────────────

def tune_thresholds(
    probs:       np.ndarray,
    truths:      np.ndarray,
    labels:      list[str],
    grid:        np.ndarray | None = None,
) -> dict:
    """
    For each label, sweep thresholds and pick the one that maximises F1.
    Returns {label: best_threshold}.
    """
    if grid is None:
        grid = np.arange(0.05, 0.96, 0.05)

    thresholds = {}
    print(f"\n{'─'*58}")
    print("  Threshold tuning on validation set")
    print(f"{'─'*58}")
    print(f"  {'Label':<22} {'Best-thr':>8}  {'Val-F1':>7}")
    print(f"  {'─'*42}")

    for i, label in enumerate(labels):
        best_t, best_f1 = 0.5, 0.0
        for t in grid:
            preds = (probs[:, i] > t).astype(int)
            f1    = f1_score(truths[:, i], preds, zero_division=0)
            if f1 > best_f1:
                best_f1, best_t = f1, float(t)

        # Default to 0.5 when label has zero positives (avoids degenerate thresh)
        if truths[:, i].sum() == 0:
            best_t = 0.5

        thresholds[label] = round(best_t, 2)
        print(f"  {label:<22} {best_t:>8.2f}  {best_f1:>7.4f}")

    print()
    return thresholds


# ─── Full metrics on test set ─────────────────────────────────────────────────

def compute_metrics(
    probs:      np.ndarray,
    truths:     np.ndarray,
    labels:     list[str],
    thresholds: dict,
) -> dict:
    preds = np.zeros_like(probs, dtype=int)
    for i, label in enumerate(labels):
        preds[:, i] = (probs[:, i] > thresholds.get(label, 0.5)).astype(int)

    macro_f1   = f1_score(truths, preds, average="macro",   zero_division=0)
    micro_f1   = f1_score(truths, preds, average="micro",   zero_division=0)
    hamming    = float(np.mean(preds != truths.astype(int)))

    per_label = {}
    for i, label in enumerate(labels):
        t = truths[:, i].astype(int)
        p = preds[:, i]
        pr = probs[:, i]

        auc = 0.0
        if t.sum() > 0 and (1 - t).sum() > 0:
            try:
                auc = float(roc_auc_score(t, pr))
            except Exception:
                pass

        per_label[label] = {
            "f1":        round(float(f1_score(t, p, zero_division=0)), 4),
            "precision": round(float(precision_score(t, p, zero_division=0)), 4),
            "recall":    round(float(recall_score(t, p, zero_division=0)), 4),
            "auc_roc":   round(auc, 4),
            "support":   int(t.sum()),
            "threshold": thresholds.get(label, 0.5),
        }

    return {
        "macro_f1":    round(macro_f1, 4),
        "micro_f1":    round(micro_f1, 4),
        "hamming_loss":round(hamming, 4),
        "per_label":   per_label,
    }


def print_metrics(metrics: dict, labels: list[str]) -> None:
    print(f"\n{'='*70}")
    print(f"  TEST SET RESULTS")
    print(f"{'='*70}")
    print(f"  Macro-F1    : {metrics['macro_f1']:.4f}")
    print(f"  Micro-F1    : {metrics['micro_f1']:.4f}")
    print(f"  Hamming Loss: {metrics['hamming_loss']:.4f}")
    print(f"\n  {'Label':<22} {'F1':>6}  {'Prec':>6}  {'Rec':>6}  {'AUC':>6}  {'Supp':>6}  {'Thr':>5}")
    print(f"  {'─'*62}")
    for label in labels:
        m   = metrics["per_label"][label]
        bar = "█" * int(m["f1"] * 15)
        low = " ←" if m["f1"] < 0.5 else ""
        print(
            f"  {label:<22} {m['f1']:>6.3f}  {m['precision']:>6.3f}  "
            f"{m['recall']:>6.3f}  {m['auc_roc']:>6.3f}  {m['support']:>6,}  "
            f"{m['threshold']:>5.2f}  {bar}{low}"
        )
    print(f"{'='*70}\n")


# ─── Main ─────────────────────────────────────────────────────────────────────

def evaluate(config_path: str = "configs/config.yaml") -> dict:
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    labels   = cfg["labels"]
    data_cfg = cfg["data"]
    out_cfg  = cfg["outputs"]
    inf_cfg  = cfg["inference"]

    device    = get_device(cfg["device"]["preferred"], cfg["device"]["fallback"])
    tokenizer = load_tokenizer(cfg["model"]["name"])
    model     = build_model(cfg, device)

    # Load best checkpoint
    best_ckpt = Path(out_cfg["best_model_dir"]) / "best.pt"
    if not best_ckpt.exists():
        raise FileNotFoundError(
            f"No checkpoint found at {best_ckpt}. Run training first:\n"
            "  .venv/bin/python -m src.train"
        )
    load_checkpoint(model, str(best_ckpt), device)

    # Build loaders (no shuffle)
    loader_kwargs = dict(num_workers=0, pin_memory=False)
    bs            = cfg["training"]["batch_size"] * 2
    max_len       = cfg["model"]["max_seq_len"]

    val_loader = DataLoader(
        BiasDataset(data_cfg["val_file"], tokenizer, max_len, labels),
        batch_size=bs, shuffle=False, **loader_kwargs,
    )
    test_loader = DataLoader(
        BiasDataset(data_cfg["test_file"], tokenizer, max_len, labels),
        batch_size=bs, shuffle=False, **loader_kwargs,
    )

    # ── Threshold tuning on val ───────────────────────────────────────────────
    logger.info("Collecting val-set probabilities for threshold tuning …")
    val_probs, val_truths = collect_probs(model, val_loader, device)
    thresholds = tune_thresholds(val_probs, val_truths, labels)

    # Save thresholds
    thr_path = Path(inf_cfg["threshold_file"])
    thr_path.parent.mkdir(parents=True, exist_ok=True)
    with open(thr_path, "w") as f:
        json.dump(thresholds, f, indent=2)
    logger.info(f"Thresholds saved → {thr_path}")

    # ── Final test evaluation ─────────────────────────────────────────────────
    logger.info("Collecting test-set probabilities …")
    test_probs, test_truths = collect_probs(model, test_loader, device)
    metrics = compute_metrics(test_probs, test_truths, labels, thresholds)
    print_metrics(metrics, labels)

    # Save full metrics JSON
    metrics_path = Path(out_cfg["logs_dir"]) / "test_metrics.json"
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    logger.info(f"Metrics saved → {metrics_path}")

    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate trained bias classifier")
    parser.add_argument("--config", default="configs/config.yaml")
    args = parser.parse_args()
    evaluate(config_path=args.config)
