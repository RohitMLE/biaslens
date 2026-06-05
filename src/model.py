"""
DeBERTa-v3-base + multi-label classification head.

Architecture:
  DeBERTa-v3-base  →  dropout  →  Linear(hidden, 15)
  Loss: BCEWithLogitsLoss (sigmoid applied externally at inference)

The model returns raw logits — no sigmoid inside forward().
Apply torch.sigmoid() at inference or use BCEWithLogitsLoss during training.
"""

import logging
from pathlib import Path
from typing import Optional

import torch
import torch.nn as nn
from transformers import AutoConfig, AutoModel, AutoTokenizer

logger = logging.getLogger(__name__)


# ─── Model ────────────────────────────────────────────────────────────────────

class BiasClassifier(nn.Module):
    def __init__(
        self,
        model_name:  str,
        num_labels:  int,
        dropout:     float = 0.1,
    ):
        super().__init__()
        self.config   = AutoConfig.from_pretrained(model_name)
        # ignore_mismatched_sizes silences the pre-training head keys that
        # are present in deberta-v3-base weights but absent from AutoModel
        self.backbone = AutoModel.from_pretrained(
            model_name, ignore_mismatched_sizes=True
        )
        self.dropout  = nn.Dropout(dropout)
        self.head     = nn.Linear(self.config.hidden_size, num_labels)

        # Init head weights to small values for stable early training
        nn.init.normal_(self.head.weight, std=0.02)
        nn.init.zeros_(self.head.bias)

    def forward(
        self,
        input_ids:      torch.Tensor,   # (B, L)
        attention_mask: torch.Tensor,   # (B, L)
    ) -> torch.Tensor:                  # (B, num_labels)
        out      = self.backbone(input_ids=input_ids, attention_mask=attention_mask)
        # CLS token representation from last hidden state
        cls_repr = out.last_hidden_state[:, 0, :]   # (B, H)
        cls_repr = self.dropout(cls_repr)
        return self.head(cls_repr)                   # (B, num_labels) — raw logits


# ─── Factory helpers ──────────────────────────────────────────────────────────

def get_device(preferred: str = "mps", fallback: str = "cpu") -> torch.device:
    if preferred == "mps" and torch.backends.mps.is_available():
        return torch.device("mps")
    if preferred == "cuda" and torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device(fallback)


def load_tokenizer(model_name: str) -> AutoTokenizer:
    logger.info(f"Loading tokenizer: {model_name}")
    return AutoTokenizer.from_pretrained(model_name)


def build_model(config: dict, device: torch.device) -> BiasClassifier:
    """Instantiate a fresh BiasClassifier from config and move to device."""
    m_cfg  = config["model"]
    labels = config["labels"]

    logger.info(f"Building model: {m_cfg['name']}  ({len(labels)} labels)")
    model = BiasClassifier(
        model_name  = m_cfg["name"],
        num_labels  = len(labels),
        dropout     = m_cfg["dropout"],
    )
    # Force float32 before moving to device — MPS fails on mixed-dtype matmul
    model = model.float()
    model.to(device)
    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    logger.info(f"Trainable params: {n_params / 1e6:.1f}M  on {device}")
    return model


def load_checkpoint(
    model:      BiasClassifier,
    ckpt_path:  str,
    device:     torch.device,
    strict:     bool = True,
) -> dict:
    """Load weights from a checkpoint file. Returns the saved metadata dict."""
    logger.info(f"Loading checkpoint: {ckpt_path}")
    ckpt = torch.load(ckpt_path, map_location=device, weights_only=False)
    model.load_state_dict(ckpt["model_state"], strict=strict)
    logger.info(f"  Restored epoch {ckpt.get('epoch', '?')}  "
                f"val_macro_f1={ckpt.get('val_macro_f1', 0):.4f}")
    return ckpt


def save_checkpoint(
    model:         BiasClassifier,
    optimizer:     torch.optim.Optimizer,
    epoch:         int,
    val_macro_f1:  float,
    out_path:      str,
    extra:         Optional[dict] = None,
) -> None:
    payload = {
        "model_state":  model.state_dict(),
        "optim_state":  optimizer.state_dict(),
        "epoch":        epoch,
        "val_macro_f1": val_macro_f1,
    }
    if extra:
        payload.update(extra)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    torch.save(payload, out_path)
    logger.info(f"Checkpoint saved → {out_path}  (epoch={epoch}, f1={val_macro_f1:.4f})")
