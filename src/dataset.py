"""
PyTorch Dataset + DataLoader factory for the 15-label bias classifier.

Reads the parquet splits produced by run_pipeline.py.
Each example is tokenized on-the-fly with the DeBERTa-v3 tokenizer.
"""

import logging
from pathlib import Path
from typing import Optional

import pandas as pd
import torch
from torch.utils.data import DataLoader, Dataset
from transformers import AutoTokenizer

logger = logging.getLogger(__name__)

LABELS = [
    "GENDER", "RACIAL", "SOCIOECONOMIC", "TOXICITY", "RELIGIOUS",
    "NO_BIAS", "AGE", "NATIONALITY", "STEREOTYPE", "MEDIA_FRAMING",
    "SEXUAL_ORIENTATION", "APPEARANCE", "DISABILITY", "HATE_SPEECH", "POLITICAL",
]


# ─── Dataset ─────────────────────────────────────────────────────────────────

class BiasDataset(Dataset):
    def __init__(
        self,
        source: str | pd.DataFrame,
        tokenizer: AutoTokenizer,
        max_len: int,
        labels: list[str] = LABELS,
    ):
        if isinstance(source, pd.DataFrame):
            self.df = source.reset_index(drop=True)
        else:
            self.df = pd.read_parquet(source).reset_index(drop=True)

        self.tokenizer = tokenizer
        self.max_len   = max_len
        self.labels    = labels

        # Validate columns
        missing = [l for l in self.labels if l not in self.df.columns]
        if missing:
            raise ValueError(f"Missing label columns in data: {missing}")

    def __len__(self) -> int:
        return len(self.df)

    def __getitem__(self, idx: int) -> dict:
        row  = self.df.iloc[idx]
        text = str(row["text"])

        enc = self.tokenizer(
            text,
            max_length      = self.max_len,
            padding         = "max_length",
            truncation      = True,
            return_tensors  = "pt",
        )

        label_vec = torch.tensor(
            row[self.labels].values.astype("float32"),
            dtype=torch.float,
        )

        return {
            "input_ids":      enc["input_ids"].squeeze(0),       # (max_len,)
            "attention_mask": enc["attention_mask"].squeeze(0),  # (max_len,)
            "labels":         label_vec,                         # (num_labels,)
        }


# ─── Helpers ──────────────────────────────────────────────────────────────────

def compute_pos_weights(
    train_df: pd.DataFrame,
    labels: list[str] = LABELS,
    max_weight: float = 20.0,
) -> torch.Tensor:
    """
    Per-label positive-class weights for BCEWithLogitsLoss.
    weight_i = (# negative) / (# positive), capped at max_weight.
    Prevents very rare labels from receiving astronomically large gradients.
    """
    weights = []
    total   = len(train_df)
    for label in labels:
        n_pos = int(train_df[label].sum())
        n_neg = total - n_pos
        w = (n_neg / n_pos) if n_pos > 0 else max_weight
        weights.append(min(w, max_weight))
    weights_tensor = torch.tensor(weights, dtype=torch.float)
    logger.info("pos_weights: " + " ".join(f"{l}={w:.1f}" for l, w in zip(labels, weights)))
    return weights_tensor


def create_dataloaders(
    config: dict,
    tokenizer: AutoTokenizer,
    labels: list[str] = LABELS,
) -> tuple[DataLoader, DataLoader, DataLoader, torch.Tensor]:
    """
    Returns (train_loader, val_loader, test_loader, pos_weights).
    pos_weights are computed from the training split.
    """
    data_cfg     = config["data"]
    train_cfg    = config["training"]

    train_df = pd.read_parquet(data_cfg["train_file"])
    val_df   = pd.read_parquet(data_cfg["val_file"])
    test_df  = pd.read_parquet(data_cfg["test_file"])

    max_len  = config["model"]["max_seq_len"]
    bs       = train_cfg["batch_size"]

    train_ds = BiasDataset(train_df, tokenizer, max_len, labels)
    val_ds   = BiasDataset(val_df,   tokenizer, max_len, labels)
    test_ds  = BiasDataset(test_df,  tokenizer, max_len, labels)

    # num_workers=0 avoids MPS/fork issues on Apple Silicon
    loader_kwargs = dict(num_workers=0, pin_memory=False)

    train_loader = DataLoader(train_ds, batch_size=bs,   shuffle=True,  **loader_kwargs)
    val_loader   = DataLoader(val_ds,   batch_size=bs*2, shuffle=False, **loader_kwargs)
    test_loader  = DataLoader(test_ds,  batch_size=bs*2, shuffle=False, **loader_kwargs)

    pos_weights  = compute_pos_weights(train_df, labels)

    logger.info(
        f"Dataloaders: train={len(train_ds):,}  "
        f"val={len(val_ds):,}  test={len(test_ds):,}"
    )
    return train_loader, val_loader, test_loader, pos_weights
