"""
Entry point: runs all three data pipeline steps in sequence.

Usage:
    .venv/bin/python run_pipeline.py
"""
import logging
import yaml

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def main():
    with open("configs/config.yaml") as f:
        cfg = yaml.safe_load(f)
    d = cfg["data"]

    # ── Step 1 ────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  STEP 1 / 3  —  Downloading datasets")
    print("=" * 60)
    from src.data.download import download_all
    dl = download_all(raw_dir=d["raw_dir"])
    ok  = [k for k, v in dl.items() if v]
    bad = [k for k, v in dl.items() if not v]
    logger.info(f"Downloaded: {ok}")
    if bad:
        logger.warning(f"Skipped (failed): {bad}")

    if not ok:
        raise RuntimeError("No datasets downloaded — cannot continue.")

    # ── Step 2 ────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  STEP 2 / 3  —  Normalising datasets")
    print("=" * 60)
    from src.data.normalize import normalize_all
    normalize_all(raw_dir=d["raw_dir"], processed_dir=d["processed_dir"])

    # ── Step 3 ────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  STEP 3 / 3  —  Augmenting gap labels")
    print("=" * 60)
    from src.data.augment import augment_all
    augment_all(
        processed_dir=d["processed_dir"],
        min_per_label=d["min_examples_per_label"],
        seed=d["seed"],
    )

    # ── Step 4 ────────────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  STEP 4 / 4  —  Merging & splitting")
    print("=" * 60)
    from src.data.merge import merge_and_split
    stats = merge_and_split(
        processed_dir=d["processed_dir"],
        splits_dir=d["splits_dir"],
        train_ratio=d["train_ratio"],
        val_ratio=d["val_ratio"],
        seed=d["seed"],
    )

    print("\n" + "=" * 60)
    print("  PIPELINE COMPLETE")
    print("=" * 60)
    print(f"  Train : {stats['train_size']:>8,}  →  {d['splits_dir']}/train.parquet")
    print(f"  Val   : {stats['val_size']:>8,}  →  {d['splits_dir']}/val.parquet")
    print(f"  Test  : {stats['test_size']:>8,}  →  {d['splits_dir']}/test.parquet")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
