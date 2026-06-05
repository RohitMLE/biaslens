"""
tune_thresholds.py
──────────────────
Find the optimal per-label classification threshold using the validation set.

For each of the 15 bias labels, sweeps thresholds from 0.05 to 0.95 and picks
the value that maximises label-level F1 on val.parquet.

Saves results to: outputs/best_model/thresholds.json

Usage:
    python tune_thresholds.py
    python tune_thresholds.py --checkpoint outputs/best_model/best.pt
    python tune_thresholds.py --beta 0.5    # favour precision over recall
    python tune_thresholds.py --beta 2.0    # favour recall over precision
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.metrics import f1_score, precision_score, recall_score

sys.path.insert(0, ".")

LABELS = [
    "GENDER", "RACIAL", "SOCIOECONOMIC", "TOXICITY", "RELIGIOUS",
    "NO_BIAS", "AGE", "NATIONALITY", "STEREOTYPE", "MEDIA_FRAMING",
    "SEXUAL_ORIENTATION", "APPEARANCE", "DISABILITY", "HATE_SPEECH", "POLITICAL"
]
VAL_PARQUET   = "data/splits/val.parquet"
THRESHOLDS_OUT = "outputs/best_model/thresholds.json"
SWEEP         = np.arange(0.05, 0.96, 0.05).tolist()   # 19 candidate thresholds


def get_all_probs(predictor, texts, batch_size=64):
    """Run inference and return raw sigmoid probabilities (N x 15)."""
    all_probs = []
    for i in range(0, len(texts), batch_size):
        chunk = texts[i : i + batch_size]
        probs = predictor._get_probs(chunk)   # (B x 15)
        all_probs.append(probs.numpy())
        if (i + batch_size) % 640 == 0:
            print(f"  Inference: {min(i+batch_size, len(texts))}/{len(texts)}")
    return np.vstack(all_probs)   # (N x 15)


def fbeta_score(y_true, y_pred, beta=1.0):
    p = precision_score(y_true, y_pred, zero_division=0)
    r = recall_score(y_true, y_pred, zero_division=0)
    if p + r == 0:
        return 0.0
    return (1 + beta**2) * p * r / (beta**2 * p + r)


def tune(probs: np.ndarray, y_true: np.ndarray, beta: float = 1.0):
    """Sweep thresholds for each label, return best threshold + metrics."""
    results = {}
    for i, label in enumerate(LABELS):
        col_true = y_true[:, i]
        col_prob = probs[:, i]
        support  = int(col_true.sum())

        best_thresh = 0.5
        best_score  = -1.0
        best_p = best_r = 0.0

        for t in SWEEP:
            col_pred = (col_prob >= t).astype(int)
            score    = fbeta_score(col_true, col_pred, beta)
            if score > best_score:
                best_score  = score
                best_thresh = round(t, 2)
                best_p      = precision_score(col_true, col_pred, zero_division=0)
                best_r      = recall_score(col_true, col_pred, zero_division=0)

        results[label] = {
            "threshold": best_thresh,
            "f1":        round(best_score, 4),
            "precision": round(best_p, 4),
            "recall":    round(best_r, 4),
            "support":   support,
        }
    return results


def print_report(before: dict, after: dict, beta: float):
    print(f"\n{'='*72}")
    print(f"  THRESHOLD TUNING RESULTS  (β={beta})")
    print(f"{'='*72}")
    print(f"  {'Label':<22} {'Old Thr':>8} {'New Thr':>8}  {'Old F1':>8} {'New F1':>8}  {'Δ F1':>8}")
    print(f"  {'-'*68}")

    old_macro = np.mean([v["f1"] for v in before.values()])
    new_macro = np.mean([v["f1"] for v in after.values()])

    for label in LABELS:
        b = before[label]; a = after[label]
        delta = a["f1"] - b["f1"]
        arrow = "↑" if delta > 0.001 else ("↓" if delta < -0.001 else " ")
        print(f"  {label:<22} {b['threshold']:>8.2f} {a['threshold']:>8.2f}  "
              f"{b['f1']:>8.4f} {a['f1']:>8.4f}  {arrow}{abs(delta):>7.4f}")

    print(f"  {'-'*68}")
    delta_macro = new_macro - old_macro
    arrow = "↑" if delta_macro > 0 else "↓"
    print(f"  {'MACRO AVERAGE':<22} {'0.50':>8} {'tuned':>8}  "
          f"{old_macro:>8.4f} {new_macro:>8.4f}  {arrow}{abs(delta_macro):>7.4f}")
    print(f"{'='*72}")
    print(f"  Improvement: {arrow}{abs(delta_macro):.4f} macro-F1  "
          f"({old_macro:.4f} → {new_macro:.4f})")
    print(f"{'='*72}\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", default="outputs/best_model/best.pt")
    parser.add_argument("--val",        default=VAL_PARQUET)
    parser.add_argument("--out",        default=THRESHOLDS_OUT)
    parser.add_argument("--beta",       type=float, default=1.0,
                        help="Beta for F-beta score. 1=F1, <1=precision, >1=recall")
    args = parser.parse_args()

    # ── Load val set ──────────────────────────────────────────────────────────
    print(f"Loading validation set: {args.val}")
    df = pd.read_parquet(args.val)
    available = [l for l in LABELS if l in df.columns]
    texts  = df["text"].tolist()
    y_true = df[available].values.astype(int)
    print(f"  {len(texts)} examples, {len(available)} labels")

    # ── Load model ────────────────────────────────────────────────────────────
    print(f"\nLoading checkpoint: {args.checkpoint}")
    from src.predict import BiasPredictor
    predictor = BiasPredictor(checkpoint=args.checkpoint)

    # ── Get raw probabilities (bypass threshold) ──────────────────────────────
    print(f"\nRunning inference on {len(texts)} val examples...")
    probs = get_all_probs(predictor, texts)
    print(f"  Done. Probs shape: {probs.shape}")

    # ── Baseline metrics at threshold=0.5 ─────────────────────────────────────
    print("\nComputing baseline (threshold=0.5)...")
    baseline = {}
    for i, label in enumerate(available):
        col_true = y_true[:, i]
        col_pred = (probs[:, i] >= 0.5).astype(int)
        baseline[label] = {
            "threshold": 0.5,
            "f1":        round(f1_score(col_true, col_pred, zero_division=0), 4),
            "precision": round(precision_score(col_true, col_pred, zero_division=0), 4),
            "recall":    round(recall_score(col_true, col_pred, zero_division=0), 4),
            "support":   int(col_true.sum()),
        }

    # ── Tune thresholds ───────────────────────────────────────────────────────
    print(f"Sweeping {len(SWEEP)} thresholds per label (β={args.beta})...")
    tuned = tune(probs, y_true, beta=args.beta)

    # ── Print comparison ──────────────────────────────────────────────────────
    print_report(baseline, tuned, args.beta)

    # ── Save thresholds ───────────────────────────────────────────────────────
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    threshold_map = {label: tuned[label]["threshold"] for label in available}
    with open(args.out, "w") as f:
        json.dump(threshold_map, f, indent=2)
    print(f"Saved thresholds → {args.out}")
    print(json.dumps(threshold_map, indent=2))


if __name__ == "__main__":
    main()
