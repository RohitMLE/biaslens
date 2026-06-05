"""
Inference module for the 15-label DeBERTa-v3-base bias classifier.

Features:
  - Single text or batch prediction
  - Per-label confidence scores
  - Automatic NO_BIAS mutual-exclusivity enforcement
  - Per-label tuned thresholds loaded from outputs/thresholds.json
  - Interactive CLI mode

Usage:
    # Python API
    from src.predict import BiasPredictor
    p = BiasPredictor()
    print(p.predict("Women should not be allowed to vote."))

    # CLI (interactive)
    .venv/bin/python -m src.predict

    # CLI (single text)
    .venv/bin/python -m src.predict --text "Your text here"

    # CLI (batch from file, one text per line)
    .venv/bin/python -m src.predict --file input.txt --output results.json
"""

import argparse
import json
import logging
from pathlib import Path
from typing import Optional

import torch
import yaml

from src.dataset import LABELS
from src.model import build_model, get_device, load_checkpoint, load_tokenizer

logger = logging.getLogger(__name__)


# ─── Predictor class ──────────────────────────────────────────────────────────

class BiasPredictor:
    def __init__(
        self,
        config_path: str   = "configs/config.yaml",
        checkpoint:  str   = "outputs/best_model/best.pt",
        threshold_file: str | None = None,
    ):
        with open(config_path) as f:
            cfg = yaml.safe_load(f)

        self.cfg        = cfg
        self.labels     = cfg["labels"]
        self.max_len    = cfg["model"]["max_seq_len"]
        self.no_bias_idx = cfg.get("no_bias_index", self.labels.index("NO_BIAS"))

        self.device    = get_device(cfg["device"]["preferred"], cfg["device"]["fallback"])
        self.tokenizer = load_tokenizer(cfg["model"]["name"])
        self.model     = build_model(cfg, self.device)

        ckpt_path = checkpoint or str(Path(cfg["outputs"]["best_model_dir"]) / "best.pt")
        if not Path(ckpt_path).exists():
            raise FileNotFoundError(
                f"Checkpoint not found: {ckpt_path}\n"
                "Train first: .venv/bin/python -m src.train"
            )
        load_checkpoint(self.model, ckpt_path, self.device)
        self.model.eval()

        # Load per-label thresholds (fall back to default 0.5)
        thr_path = threshold_file or cfg["inference"].get("threshold_file", "")
        self.thresholds = self._load_thresholds(thr_path)

        logger.info(
            f"BiasPredictor ready  device={self.device}  "
            f"labels={len(self.labels)}  checkpoint={ckpt_path}"
        )

    def _load_thresholds(self, path: str) -> dict:
        if path and Path(path).exists():
            with open(path) as f:
                t = json.load(f)
            logger.info(f"Loaded per-label thresholds from {path}")
            return t
        default = cfg_default = self.cfg["inference"].get("default_threshold", 0.5)
        logger.info(f"Using default threshold={default} for all labels")
        return {l: default for l in self.labels}

    # ── Core inference ────────────────────────────────────────────────────────

    @torch.no_grad()
    def _get_probs(self, texts: list[str]) -> torch.Tensor:
        enc = self.tokenizer(
            texts,
            max_length     = self.max_len,
            padding        = "max_length",
            truncation     = True,
            return_tensors = "pt",
        )
        input_ids  = enc["input_ids"].to(self.device)
        attn_mask  = enc["attention_mask"].to(self.device)
        logits     = self.model(input_ids, attn_mask)
        return torch.sigmoid(logits).cpu().float()

    def _probs_to_result(self, probs: torch.Tensor, text: str) -> dict:
        prob_dict = {label: round(float(probs[i]), 4) for i, label in enumerate(self.labels)}

        # Apply per-label thresholds
        active = [
            label for i, label in enumerate(self.labels)
            if float(probs[i]) > self.thresholds.get(label, 0.5)
        ]

        # NO_BIAS mutual exclusivity:
        # If any bias label fires, remove NO_BIAS from active set.
        # If nothing fires, force NO_BIAS on.
        bias_labels = [l for l in active if l != "NO_BIAS"]
        if bias_labels:
            active = bias_labels
        elif not active:
            active = ["NO_BIAS"]

        return {
            "text":        text,
            "labels":      active,
            "confidences": {l: prob_dict[l] for l in active},
            "all_scores":  prob_dict,
        }

    # ── Public API ────────────────────────────────────────────────────────────

    def predict(self, text: str) -> dict:
        """Predict bias labels for a single text string."""
        probs = self._get_probs([text])[0]
        return self._probs_to_result(probs, text)

    def predict_batch(self, texts: list[str], batch_size: int = 32) -> list[dict]:
        """Predict bias labels for a list of texts."""
        results = []
        for i in range(0, len(texts), batch_size):
            chunk = texts[i : i + batch_size]
            probs = self._get_probs(chunk)
            for text, p in zip(chunk, probs):
                results.append(self._probs_to_result(p, text))
        return results


# ─── Pretty printing ──────────────────────────────────────────────────────────

def _print_result(result: dict) -> None:
    print(f"\n{'─'*60}")
    print(f"  Text   : {result['text'][:80]}{'…' if len(result['text']) > 80 else ''}")
    print(f"  Labels : {', '.join(result['labels']) if result['labels'] else 'NONE'}")

    if result["labels"] != ["NO_BIAS"]:
        print(f"\n  Confidence scores:")
        # Show all scores sorted desc, highlight active ones
        sorted_scores = sorted(result["all_scores"].items(), key=lambda x: -x[1])
        for label, score in sorted_scores:
            active_marker = " ✓" if label in result["labels"] else ""
            bar = "█" * int(score * 20)
            print(f"    {label:<22} {score:.3f}  {bar}{active_marker}")
    print()


# ─── CLI ──────────────────────────────────────────────────────────────────────

def _interactive_loop(predictor: BiasPredictor) -> None:
    print("\nBias Classifier — Interactive Mode")
    print("Type text and press Enter. Type 'quit' to exit.\n")
    while True:
        try:
            text = input(">>> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not text or text.lower() in ("quit", "exit", "q"):
            break
        _print_result(predictor.predict(text))


def main() -> None:
    logging.basicConfig(level=logging.WARNING)   # quiet for CLI
    parser = argparse.ArgumentParser(description="Bias classifier inference")
    parser.add_argument("--config",     default="configs/config.yaml")
    parser.add_argument("--checkpoint", default="outputs/best_model/best.pt")
    parser.add_argument("--text",       default=None, help="Single text to classify")
    parser.add_argument("--file",       default=None, help="Path to text file (one per line)")
    parser.add_argument("--output",     default=None, help="Save batch results to JSON")
    args = parser.parse_args()

    predictor = BiasPredictor(config_path=args.config, checkpoint=args.checkpoint)

    if args.text:
        _print_result(predictor.predict(args.text))

    elif args.file:
        lines = Path(args.file).read_text().splitlines()
        lines = [l.strip() for l in lines if l.strip()]
        print(f"Running inference on {len(lines):,} texts …")
        results = predictor.predict_batch(lines)
        if args.output:
            Path(args.output).write_text(json.dumps(results, indent=2))
            print(f"Saved {len(results):,} results → {args.output}")
        else:
            for r in results:
                _print_result(r)

    else:
        _interactive_loop(predictor)


if __name__ == "__main__":
    main()
