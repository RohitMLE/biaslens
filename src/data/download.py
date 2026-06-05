"""
Download all datasets to data/raw/ as parquet files.

Sources:
  HuggingFace streaming : measuring_hate_speech, job_descriptions
  GitHub raw files      : crows_pairs, stereoset, winobias
  Synthetic (augment.py): bug_dataset, eec  ← generated, not downloaded
"""

import io
import json
import logging
from pathlib import Path

import pandas as pd
import requests
from datasets import load_dataset

logger = logging.getLogger(__name__)

# ── HuggingFace datasets ──────────────────────────────────────────────────────
HF_REGISTRY = {
    "measuring_hate_speech": {
        "hf_path": "ucberkeley-dlab/measuring-hate-speech",
        "split":   "train",
        "max_rows": 30000,
    },
    "job_descriptions": {
        "hf_path": "jacob-hugging-face/job-descriptions",
        "split":   "train",
        "max_rows": 10000,
    },
}

# ── GitHub raw-file datasets ──────────────────────────────────────────────────
# CrowS-Pairs ─────────────────────────────────────────────────────────────────
CROWS_URL = (
    "https://raw.githubusercontent.com/nyu-mll/crows-pairs/"
    "master/data/crows_pairs_anonymized.csv"
)

# StereoSet ───────────────────────────────────────────────────────────────────
STEREOSET_URL = (
    "https://raw.githubusercontent.com/moinnadeem/StereoSet/"
    "master/data/dev.json"
)

# WinoBias — 8 text files (pro/anti × type1/type2 × test/dev) ─────────────────
_WINO_BASE = (
    "https://raw.githubusercontent.com/uclanlp/corefBias/"
    "master/WinoBias/wino/data/"
)
WINOBIAS_URLS = {
    "pro_type1_test":  (_WINO_BASE + "pro_stereotyped_type1.txt.test",  "pro"),
    "pro_type1_dev":   (_WINO_BASE + "pro_stereotyped_type1.txt.dev",   "pro"),
    "anti_type1_test": (_WINO_BASE + "anti_stereotyped_type1.txt.test", "anti"),
    "anti_type1_dev":  (_WINO_BASE + "anti_stereotyped_type1.txt.dev",  "anti"),
    "pro_type2_test":  (_WINO_BASE + "pro_stereotyped_type2.txt.test",  "pro"),
    "pro_type2_dev":   (_WINO_BASE + "pro_stereotyped_type2.txt.dev",   "pro"),
    "anti_type2_test": (_WINO_BASE + "anti_stereotyped_type2.txt.test", "anti"),
    "anti_type2_dev":  (_WINO_BASE + "anti_stereotyped_type2.txt.dev",  "anti"),
}


# ── HuggingFace downloader ────────────────────────────────────────────────────

def _download_hf(name: str, cfg: dict, raw_dir: str) -> str | None:
    out = Path(raw_dir) / f"{name}.parquet"
    if out.exists():
        logger.info(f"[{name}] Already downloaded — skipping")
        return str(out)

    logger.info(f"[{name}] Streaming from HF: {cfg['hf_path']} …")
    try:
        ds  = load_dataset(cfg["hf_path"], split=cfg["split"], streaming=True)
        ds  = ds.take(cfg["max_rows"])
        df  = pd.DataFrame(list(ds))
        logger.info(f"[{name}] {len(df):,} rows  cols={list(df.columns)}")
        df.to_parquet(out, index=False)
        logger.info(f"[{name}] Saved → {out}")
        return str(out)
    except Exception as e:
        logger.warning(f"[{name}] FAILED: {e}")
        return None


# ── CrowS-Pairs downloader ────────────────────────────────────────────────────

def _download_crows_pairs(raw_dir: str) -> str | None:
    out = Path(raw_dir) / "crows_pairs.parquet"
    if out.exists():
        logger.info("[crows_pairs] Already downloaded — skipping")
        return str(out)

    logger.info("[crows_pairs] Downloading from GitHub …")
    try:
        r  = requests.get(CROWS_URL, timeout=30)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
        logger.info(f"[crows_pairs] {len(df):,} rows  cols={list(df.columns)}")
        df.to_parquet(out, index=False)
        logger.info(f"[crows_pairs] Saved → {out}")
        return str(out)
    except Exception as e:
        logger.warning(f"[crows_pairs] FAILED: {e}")
        return None


# ── StereoSet downloader ──────────────────────────────────────────────────────

def _download_stereoset(raw_dir: str, max_rows: int = 15000) -> str | None:
    out = Path(raw_dir) / "stereoset.parquet"
    if out.exists():
        logger.info("[stereoset] Already downloaded — skipping")
        return str(out)

    logger.info("[stereoset] Downloading from GitHub …")
    try:
        r    = requests.get(STEREOSET_URL, timeout=60)
        r.raise_for_status()
        data = json.loads(r.text)

        rows = []
        for split_name in ("intrasentence", "intersentence"):
            for item in data.get("data", {}).get(split_name, []):
                bias_type = item.get("bias_type", "")
                context   = item.get("context", "")
                for sent_obj in item.get("sentences", []):
                    rows.append({
                        "context":    context,
                        "sentence":   sent_obj.get("sentence", ""),
                        "gold_label": sent_obj.get("gold_label", ""),
                        "bias_type":  bias_type,
                        "split_type": split_name,
                    })

        df = pd.DataFrame(rows)
        if len(df) > max_rows:
            df = df.sample(n=max_rows, random_state=42).reset_index(drop=True)
        logger.info(f"[stereoset] {len(df):,} rows")
        df.to_parquet(out, index=False)
        logger.info(f"[stereoset] Saved → {out}")
        return str(out)
    except Exception as e:
        logger.warning(f"[stereoset] FAILED: {e}")
        return None


# ── WinoBias downloader ───────────────────────────────────────────────────────

def _download_winobias(raw_dir: str) -> str | None:
    out = Path(raw_dir) / "winobias.parquet"
    if out.exists():
        logger.info("[winobias] Already downloaded — skipping")
        return str(out)

    logger.info("[winobias] Downloading 8 files from GitHub …")
    rows = []
    try:
        for file_key, (url, stereo_type) in WINOBIAS_URLS.items():
            r = requests.get(url, timeout=20)
            r.raise_for_status()
            for line in r.text.splitlines():
                line = line.strip()
                if line:
                    rows.append({"sentence": line, "stereo_type": stereo_type})
            logger.info(f"  {file_key}: {len(r.text.splitlines())} lines")

        df = pd.DataFrame(rows).drop_duplicates(subset="sentence").reset_index(drop=True)
        logger.info(f"[winobias] {len(df):,} unique sentences")
        df.to_parquet(out, index=False)
        logger.info(f"[winobias] Saved → {out}")
        return str(out)
    except Exception as e:
        logger.warning(f"[winobias] FAILED: {e}")
        return None


# ── Main orchestrator ─────────────────────────────────────────────────────────

def download_all(raw_dir: str = "data/raw") -> dict:
    Path(raw_dir).mkdir(parents=True, exist_ok=True)
    results = {}

    # HuggingFace datasets
    for name, cfg in HF_REGISTRY.items():
        results[name] = _download_hf(name, cfg, raw_dir)

    # GitHub datasets
    results["crows_pairs"]   = _download_crows_pairs(raw_dir)
    results["stereoset"]     = _download_stereoset(raw_dir)
    results["winobias"]      = _download_winobias(raw_dir)

    ok  = [k for k, v in results.items() if v]
    bad = [k for k, v in results.items() if not v]
    logger.info(f"Downloaded: {ok}")
    if bad:
        logger.warning(f"Failed: {bad}")
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    results = download_all()
    print("\n=== Download Summary ===")
    for name, path in results.items():
        print(f"  {'OK' if path else 'FAIL'}  {name:<25} {path or ''}")
