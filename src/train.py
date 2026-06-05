"""
Training loop for the 15-label DeBERTa-v3-base bias classifier.

Usage:
    .venv/bin/python -m src.train                        # train from scratch
    .venv/bin/python -m src.train --resume outputs/checkpoints/best.pt
    .venv/bin/python -m src.train --config configs/config.yaml
"""

import argparse
import contextlib
import logging
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import yaml
from sklearn.metrics import f1_score
from torch.optim import AdamW
from tqdm import tqdm
from transformers import get_linear_schedule_with_warmup

from src.dataset import create_dataloaders
from src.model import (
    build_model,
    get_device,
    load_checkpoint,
    load_tokenizer,
    save_checkpoint,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger(__name__)


# ─── Autocast context (MPS / CUDA / CPU) ─────────────────────────────────────

def _autocast_ctx(device: torch.device, cfg: dict):
    """Return the right autocast context for the device."""
    use_bf16 = cfg["training"].get("bf16", False)
    use_fp16 = cfg["training"].get("fp16", False)

    if use_bf16 and device.type in ("mps", "cuda"):
        return torch.autocast(device_type=device.type, dtype=torch.bfloat16)
    if use_fp16 and device.type == "cuda":
        return torch.autocast(device_type="cuda", dtype=torch.float16)
    return contextlib.nullcontext()


# ─── One training epoch ───────────────────────────────────────────────────────

def train_epoch(
    model:      nn.Module,
    loader,
    optimizer:  torch.optim.Optimizer,
    scheduler,
    criterion:  nn.Module,
    device:     torch.device,
    cfg:        dict,
) -> float:
    model.train()
    train_cfg   = cfg["training"]
    grad_accum  = train_cfg["gradient_accumulation_steps"]
    max_norm    = train_cfg["max_grad_norm"]
    amp         = _autocast_ctx(device, cfg)

    running_loss = 0.0
    optimizer.zero_grad()

    pbar = tqdm(enumerate(loader), total=len(loader), desc="  train", leave=False)
    for step, batch in pbar:
        input_ids  = batch["input_ids"].to(device)
        attn_mask  = batch["attention_mask"].to(device)
        labels     = batch["labels"].to(device)

        with amp:
            logits = model(input_ids, attn_mask)
            loss   = criterion(logits, labels) / grad_accum

        loss.backward()
        running_loss += loss.item() * grad_accum   # un-scale for logging

        if (step + 1) % grad_accum == 0:
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()

        pbar.set_postfix(loss=f"{running_loss / (step + 1):.4f}",
                         lr=f"{scheduler.get_last_lr()[0]:.2e}")

    # Handle leftover steps when len(loader) % grad_accum != 0
    if len(loader) % grad_accum != 0:
        torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm)
        optimizer.step()
        scheduler.step()
        optimizer.zero_grad()

    return running_loss / len(loader)


# ─── Validation / evaluation ──────────────────────────────────────────────────

def evaluate(
    model:     nn.Module,
    loader,
    criterion: nn.Module,
    device:    torch.device,
    labels:    list[str],
    threshold: float = 0.5,
) -> tuple[float, float, np.ndarray]:
    """Returns (avg_loss, macro_f1, per_label_f1_array)."""
    model.eval()
    all_logits, all_labels, total_loss = [], [], 0.0

    with torch.no_grad():
        for batch in tqdm(loader, desc="  eval ", leave=False):
            input_ids  = batch["input_ids"].to(device)
            attn_mask  = batch["attention_mask"].to(device)
            label_t    = batch["labels"].to(device)

            logits = model(input_ids, attn_mask)
            loss   = criterion(logits, label_t)
            total_loss += loss.item()

            all_logits.append(torch.sigmoid(logits).cpu().float().numpy())
            all_labels.append(label_t.cpu().float().numpy())

    probs  = np.vstack(all_logits)   # (N, num_labels)
    truths = np.vstack(all_labels)   # (N, num_labels)
    preds  = (probs > threshold).astype(int)

    macro_f1      = f1_score(truths, preds, average="macro",  zero_division=0)
    per_label_f1  = f1_score(truths, preds, average=None,     zero_division=0)

    return total_loss / len(loader), macro_f1, per_label_f1


# ─── Pretty epoch summary ─────────────────────────────────────────────────────

def _print_summary(
    epoch:         int,
    train_loss:    float,
    val_loss:      float,
    val_macro_f1:  float,
    per_label_f1:  np.ndarray,
    labels:        list[str],
    elapsed:       float,
) -> None:
    print(f"\n{'─'*60}")
    print(f"  Epoch {epoch:02d}   "
          f"train_loss={train_loss:.4f}  val_loss={val_loss:.4f}  "
          f"val_macro_F1={val_macro_f1:.4f}   [{elapsed:.0f}s]")
    print(f"{'─'*60}")
    print(f"  {'Label':<22} {'F1':>6}")
    print(f"  {'-'*30}")
    for label, f1 in zip(labels, per_label_f1):
        bar  = "█" * int(f1 * 20)
        flag = " ←" if f1 < 0.50 else ""
        print(f"  {label:<22} {f1:>5.3f}  {bar}{flag}")
    print()


# ─── Main training function ───────────────────────────────────────────────────

def train(config_path: str = "configs/config.yaml", resume: str | None = None) -> None:
    # ── Config ────────────────────────────────────────────────────────────────
    with open(config_path) as f:
        cfg = yaml.safe_load(f)

    train_cfg = cfg["training"]
    labels    = cfg["labels"]
    out_cfg   = cfg["outputs"]

    Path(out_cfg["checkpoint_dir"]).mkdir(parents=True, exist_ok=True)
    Path(out_cfg["best_model_dir"]).mkdir(parents=True, exist_ok=True)

    best_ckpt = str(Path(out_cfg["best_model_dir"]) / "best.pt")

    # ── Setup ─────────────────────────────────────────────────────────────────
    device    = get_device(cfg["device"]["preferred"], cfg["device"]["fallback"])
    tokenizer = load_tokenizer(cfg["model"]["name"])

    logger.info(f"Device: {device}")
    logger.info("Loading data …")
    train_loader, val_loader, test_loader, pos_weights = create_dataloaders(
        cfg, tokenizer, labels
    )

    model = build_model(cfg, device)

    # ── Loss ──────────────────────────────────────────────────────────────────
    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weights.to(device))

    # ── Optimizer (no weight-decay on bias / LayerNorm) ───────────────────────
    no_decay = {"bias", "LayerNorm.weight", "layer_norm.weight"}
    grouped = [
        {
            "params":       [p for n, p in model.named_parameters()
                             if not any(nd in n for nd in no_decay)],
            "weight_decay": train_cfg["weight_decay"],
        },
        {
            "params":       [p for n, p in model.named_parameters()
                             if any(nd in n for nd in no_decay)],
            "weight_decay": 0.0,
        },
    ]
    optimizer = AdamW(grouped, lr=train_cfg["learning_rate"])

    # ── Scheduler ─────────────────────────────────────────────────────────────
    grad_accum   = train_cfg["gradient_accumulation_steps"]
    steps_per_ep = len(train_loader) // grad_accum
    total_steps  = steps_per_ep * train_cfg["epochs"]
    warmup_steps = max(1, int(total_steps * train_cfg["warmup_ratio"]))

    scheduler = get_linear_schedule_with_warmup(optimizer, warmup_steps, total_steps)

    logger.info(
        f"Scheduler: total_steps={total_steps:,}  warmup={warmup_steps:,}  "
        f"steps_per_epoch={steps_per_ep:,}"
    )

    # ── Resume from checkpoint ────────────────────────────────────────────────
    start_epoch = 1
    best_f1     = 0.0

    if resume and Path(resume).exists():
        ckpt        = load_checkpoint(model, resume, device)
        start_epoch = ckpt.get("epoch", 0) + 1
        best_f1     = ckpt.get("val_macro_f1", 0.0)
        if "optim_state" in ckpt:
            optimizer.load_state_dict(ckpt["optim_state"])
        logger.info(f"Resuming from epoch {start_epoch}  best_f1={best_f1:.4f}")

    # ── Training loop ─────────────────────────────────────────────────────────
    patience         = train_cfg["early_stopping_patience"]
    patience_counter = 0

    for epoch in range(start_epoch, train_cfg["epochs"] + 1):
        t0 = time.time()
        logger.info(f"\n{'='*60}")
        logger.info(f"Epoch {epoch} / {train_cfg['epochs']}")

        train_loss = train_epoch(
            model, train_loader, optimizer, scheduler, criterion, device, cfg
        )
        val_loss, val_f1, per_label_f1 = evaluate(
            model, val_loader, criterion, device, labels
        )

        elapsed = time.time() - t0
        _print_summary(epoch, train_loss, val_loss, val_f1, per_label_f1, labels, elapsed)

        # Per-epoch checkpoint (always keep latest)
        save_checkpoint(
            model, optimizer, epoch, val_f1,
            str(Path(out_cfg["checkpoint_dir"]) / f"epoch_{epoch:02d}.pt"),
        )

        # Best model
        if val_f1 > best_f1:
            best_f1          = val_f1
            patience_counter = 0
            save_checkpoint(model, optimizer, epoch, val_f1, best_ckpt)
            logger.info(f"  ✓ New best macro-F1: {best_f1:.4f} — saved to {best_ckpt}")
        else:
            patience_counter += 1
            logger.info(
                f"  No improvement ({patience_counter}/{patience}).  Best: {best_f1:.4f}"
            )
            if patience_counter >= patience:
                logger.info("Early stopping triggered.")
                break

    # ── Final test evaluation ─────────────────────────────────────────────────
    logger.info("\nLoading best checkpoint for final test evaluation …")
    load_checkpoint(model, best_ckpt, device)
    test_loss, test_f1, test_per_label = evaluate(
        model, test_loader, criterion, device, labels
    )

    print(f"\n{'='*60}")
    print(f"  FINAL TEST RESULTS")
    print(f"{'='*60}")
    print(f"  Loss       : {test_loss:.4f}")
    print(f"  Macro-F1   : {test_f1:.4f}")
    print(f"\n  {'Label':<22} {'F1':>6}")
    print(f"  {'-'*30}")
    for label, f1 in zip(labels, test_per_label):
        print(f"  {label:<22} {f1:.3f}")
    print(f"{'='*60}\n")

    logger.info(f"Training complete. Best val macro-F1={best_f1:.4f}  "
                f"Test macro-F1={test_f1:.4f}")


# ─── Entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train DeBERTa-v3 bias classifier")
    parser.add_argument("--config", default="configs/config.yaml",
                        help="Path to config YAML (default: configs/config.yaml)")
    parser.add_argument("--resume", default=None,
                        help="Path to checkpoint to resume from")
    args = parser.parse_args()
    train(config_path=args.config, resume=args.resume)
