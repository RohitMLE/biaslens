"""
benchmark_gpt.py
────────────────
Side-by-side comparison: Fine-tuned DeBERTa-v3 vs GPT-4o
on the held-out HR bias test set.

Usage:
    python benchmark_gpt.py                  # 200 random samples (default)
    python benchmark_gpt.py --n 100          # 100 samples
    python benchmark_gpt.py --n 0            # full test set (expensive!)
    python benchmark_gpt.py --no-gpt         # DeBERTa only (free)
"""

import argparse
import json
import os
import time
import random
import re

import pandas as pd
import numpy as np
from pathlib import Path
from dotenv import load_dotenv
from sklearn.metrics import f1_score, precision_score, recall_score

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────────────
LABELS = [
    "GENDER", "RACIAL", "SOCIOECONOMIC", "TOXICITY", "RELIGIOUS",
    "NO_BIAS", "AGE", "NATIONALITY", "STEREOTYPE", "MEDIA_FRAMING",
    "SEXUAL_ORIENTATION", "APPEARANCE", "DISABILITY", "HATE_SPEECH", "POLITICAL"
]
TEST_PARQUET   = "data/splits/test.parquet"
DEBERTA_CKPT   = "outputs/best_model/best.pt"
GPT_MODEL      = "gpt-4-turbo"          # high-end benchmark model
SAMPLE_N       = 200                    # default sample size
RESULTS_FILE   = "benchmark_results.json"

GPT_PROMPT = """You are an expert HR compliance auditor specialising in workplace bias detection.

Analyse the HR text below and classify it for bias. Return ONLY a JSON object with exactly these 15 keys, each set to 0 (not present) or 1 (present):

{{
  "GENDER": 0,
  "RACIAL": 0,
  "SOCIOECONOMIC": 0,
  "TOXICITY": 0,
  "RELIGIOUS": 0,
  "NO_BIAS": 0,
  "AGE": 0,
  "NATIONALITY": 0,
  "STEREOTYPE": 0,
  "MEDIA_FRAMING": 0,
  "SEXUAL_ORIENTATION": 0,
  "APPEARANCE": 0,
  "DISABILITY": 0,
  "HATE_SPEECH": 0,
  "POLITICAL": 0
}}

Rules:
- Set NO_BIAS=1 ONLY if there is absolutely no bias present
- If any bias label is 1, NO_BIAS must be 0
- Be precise — subtle HR language counts as bias too
- Return JSON only, no explanation

HR Text:
{text}"""


# ── DeBERTa predictor ─────────────────────────────────────────────────────────
def load_deberta():
    import sys
    sys.path.insert(0, ".")
    from src.predict import BiasPredictor
    print("Loading DeBERTa checkpoint...")
    return BiasPredictor()


def deberta_predict_batch(predictor, texts):
    results = predictor.predict_batch(texts, batch_size=32)
    preds = []
    for r in results:
        row = {l: 0 for l in LABELS}
        for label in r["labels"]:
            row[label] = 1
        preds.append(row)
    return preds


# ── GPT predictor ─────────────────────────────────────────────────────────────
def load_gpt_client():
    from openai import OpenAI
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY not found. Check your .env file.")
    return OpenAI(api_key=api_key)


def gpt_predict_single(client, text, retries=3):
    prompt = GPT_PROMPT.format(text=text[:2000])   # cap at 2k chars
    for attempt in range(retries):
        try:
            resp = client.chat.completions.create(
                model=GPT_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0,
                max_tokens=200,
            )
            raw = resp.choices[0].message.content.strip()
            # Extract JSON block
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if not match:
                raise ValueError(f"No JSON found in response: {raw[:200]}")
            parsed = json.loads(match.group())
            row = {l: int(parsed.get(l, 0)) for l in LABELS}
            return row, resp.usage.total_tokens
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
            else:
                print(f"  GPT error after {retries} attempts: {e}")
                return {l: 0 for l in LABELS}, 0


def gpt_predict_batch(client, texts):
    preds, total_tokens = [], 0
    for i, text in enumerate(texts):
        pred, tokens = gpt_predict_single(client, text)
        preds.append(pred)
        total_tokens += tokens
        if (i + 1) % 10 == 0:
            print(f"  GPT progress: {i+1}/{len(texts)} | tokens used: {total_tokens:,}")
        time.sleep(0.3)   # rate-limit buffer
    return preds, total_tokens


# ── Metrics ───────────────────────────────────────────────────────────────────
def compute_metrics(y_true: np.ndarray, y_pred: np.ndarray, label_names: list):
    """Returns per-label and macro metrics."""
    macro_f1  = f1_score(y_true, y_pred, average="macro",  zero_division=0)
    macro_p   = precision_score(y_true, y_pred, average="macro",  zero_division=0)
    macro_r   = recall_score(y_true, y_pred, average="macro",  zero_division=0)

    per_label = {}
    for i, label in enumerate(label_names):
        per_label[label] = {
            "f1":        round(f1_score(y_true[:, i], y_pred[:, i], zero_division=0), 4),
            "precision": round(precision_score(y_true[:, i], y_pred[:, i], zero_division=0), 4),
            "recall":    round(recall_score(y_true[:, i], y_pred[:, i], zero_division=0), 4),
            "support":   int(y_true[:, i].sum()),
        }
    return {
        "macro_f1":        round(macro_f1, 4),
        "macro_precision": round(macro_p, 4),
        "macro_recall":    round(macro_r, 4),
        "per_label":       per_label,
    }


# ── Report printer ────────────────────────────────────────────────────────────
def print_report(deberta_metrics, gpt_metrics=None):
    print("\n" + "=" * 78)
    print(f"  BENCHMARK RESULTS — DeBERTa-v3 (Fine-tuned) vs {GPT_MODEL}")
    print("=" * 78)

    header = f"  {'Label':<22} {'DeBERTa F1':>12}"
    if gpt_metrics:
        header += f"  {GPT_MODEL+' F1':>14}  {'Winner':>8}"
    print(header)
    print("  " + "-" * (len(header) - 2))

    deberta_wins = gpt_wins = ties = 0
    for label in LABELS:
        d = deberta_metrics["per_label"][label]
        line = f"  {label:<22} {d['f1']:>12.4f}"
        if gpt_metrics:
            g = gpt_metrics["per_label"][label]
            diff = d["f1"] - g["f1"]
            winner = "DeBERTa ✓" if diff > 0.01 else ("GPT ✓" if diff < -0.01 else "Tie")
            if diff > 0.01:   deberta_wins += 1
            elif diff < -0.01: gpt_wins += 1
            else:              ties += 1
            line += f"  {g['f1']:>14.4f}  {winner:>10}"
        print(line)

    print("  " + "-" * (len(header) - 2))
    macro_line = f"  {'MACRO AVERAGE':<22} {deberta_metrics['macro_f1']:>12.4f}"
    if gpt_metrics:
        macro_line += f"  {gpt_metrics['macro_f1']:>14.4f}"
    print(macro_line)

    if gpt_metrics:
        print(f"\n  Label wins  →  DeBERTa: {deberta_wins}   GPT-4o-mini: {gpt_wins}   Ties: {ties}")
        gap = deberta_metrics["macro_f1"] - gpt_metrics["macro_f1"]
        if gap > 0:
            print(f"  ✅ DeBERTa outperforms GPT-4o-mini by +{gap:.4f} macro-F1")
        elif gap < 0:
            print(f"  ⚠️  GPT-4o-mini leads by +{abs(gap):.4f} macro-F1 (consider more epochs)")
        else:
            print(f"  🤝 Models tied on macro-F1")

    print("=" * 78)
    print(f"  DeBERTa — Precision: {deberta_metrics['macro_precision']:.4f}  "
          f"Recall: {deberta_metrics['macro_recall']:.4f}  "
          f"F1: {deberta_metrics['macro_f1']:.4f}")
    if gpt_metrics:
        print(f"  GPT     — Precision: {gpt_metrics['macro_precision']:.4f}  "
              f"Recall: {gpt_metrics['macro_recall']:.4f}  "
              f"F1: {gpt_metrics['macro_f1']:.4f}")
    print("=" * 78)


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    global GPT_MODEL
    parser = argparse.ArgumentParser()
    parser.add_argument("--n",      type=int, default=SAMPLE_N, help="Number of test samples (0=all)")
    parser.add_argument("--no-gpt", action="store_true",        help="Skip GPT, run DeBERTa only")
    parser.add_argument("--model",  default=GPT_MODEL,          help="OpenAI model name")
    parser.add_argument("--seed",   type=int, default=42)
    args = parser.parse_args()
    GPT_MODEL = args.model

    # ── Load test set ─────────────────────────────────────────────────────────
    print(f"\nLoading test set from {TEST_PARQUET}...")
    df = pd.read_parquet(TEST_PARQUET)
    available_labels = [l for l in LABELS if l in df.columns]

    if args.n and args.n < len(df):
        df = df.sample(n=args.n, random_state=args.seed).reset_index(drop=True)
        print(f"Sampled {args.n} rows (seed={args.seed})")
    else:
        print(f"Using full test set: {len(df)} rows")

    texts  = df["text"].tolist()
    y_true = df[available_labels].values.astype(int)

    # ── DeBERTa inference ─────────────────────────────────────────────────────
    print(f"\nRunning DeBERTa inference on {len(texts)} samples...")
    predictor = load_deberta()
    t0 = time.time()
    deberta_preds = deberta_predict_batch(predictor, texts)
    deberta_time  = time.time() - t0
    y_pred_deberta = np.array([[p[l] for l in available_labels] for p in deberta_preds])
    deberta_metrics = compute_metrics(y_true, y_pred_deberta, available_labels)
    print(f"DeBERTa done in {deberta_time:.1f}s  ({1000*deberta_time/len(texts):.1f}ms/doc)")

    # ── GPT inference ─────────────────────────────────────────────────────────
    gpt_metrics = None
    gpt_time    = None
    total_tokens = 0
    if not args.no_gpt:
        cost_map = {"gpt-4-turbo": 0.003, "gpt-4o": 0.0025, "gpt-4o-mini": 0.0003, "gpt-3.5-turbo": 0.00015}
        est_cost = len(texts) * cost_map.get(GPT_MODEL, 0.003)
        print(f"\nRunning GPT ({GPT_MODEL}) on {len(texts)} samples...")
        print(f"  Estimated cost: ~${est_cost:.2f} USD")
        client = load_gpt_client()
        t0 = time.time()
        gpt_preds, total_tokens = gpt_predict_batch(client, texts)
        gpt_time = time.time() - t0
        y_pred_gpt  = np.array([[p[l] for l in available_labels] for p in gpt_preds])
        gpt_metrics = compute_metrics(y_true, y_pred_gpt, available_labels)
        print(f"GPT done in {gpt_time:.1f}s  ({1000*gpt_time/len(texts):.1f}ms/doc)  "
              f"tokens used: {total_tokens:,}  "
              f"est. cost: ${total_tokens * 0.00000015:.4f}")

    # ── Print report ──────────────────────────────────────────────────────────
    print_report(deberta_metrics, gpt_metrics)

    # ── Speed comparison ──────────────────────────────────────────────────────
    if gpt_time:
        speedup = gpt_time / deberta_time
        print(f"\n  Speed: DeBERTa is {speedup:.1f}x faster than GPT on {len(texts)} docs")
        print(f"         DeBERTa: {deberta_time:.1f}s  |  GPT: {gpt_time:.1f}s")

    # ── Save results ──────────────────────────────────────────────────────────
    output = {
        "n_samples":       len(texts),
        "deberta_metrics": deberta_metrics,
        "deberta_time_s":  round(deberta_time, 2),
        "gpt_model":       GPT_MODEL if not args.no_gpt else None,
        "gpt_metrics":     gpt_metrics,
        "gpt_time_s":      round(gpt_time, 2) if gpt_time else None,
        "gpt_tokens_used": total_tokens,
    }
    with open(RESULTS_FILE, "w") as f:
        json.dump(output, f, indent=2)
    print(f"\n  Full results saved → {RESULTS_FILE}")


if __name__ == "__main__":
    main()
