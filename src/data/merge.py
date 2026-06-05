import logging
from pathlib import Path
import pandas as pd
from sklearn.model_selection import train_test_split

logger = logging.getLogger(__name__)

LABELS = [
    "GENDER", "RACIAL", "SOCIOECONOMIC", "TOXICITY", "RELIGIOUS",
    "NO_BIAS", "AGE", "NATIONALITY", "STEREOTYPE", "MEDIA_FRAMING",
    "SEXUAL_ORIENTATION", "APPEARANCE", "DISABILITY", "HATE_SPEECH", "POLITICAL",
]


def print_distribution(df: pd.DataFrame, title: str = "Distribution") -> None:
    total = len(df)
    print(f"\n{'='*52}")
    print(f"  {title}  (n={total:,})")
    print(f"{'='*52}")
    print(f"  {'Label':<22} {'Count':>7}  {'%':>5}  Bar")
    print(f"  {'-'*48}")
    for label in LABELS:
        count = int(df[label].sum())
        pct   = 100 * count / total if total else 0
        bar   = "█" * int(pct / 2)
        print(f"  {label:<22} {count:>7,}  {pct:>4.1f}%  {bar}")
    print()


def merge_and_split(
    processed_dir: str = "data/processed",
    splits_dir:    str = "data/splits",
    train_ratio:   float = 0.80,
    val_ratio:     float = 0.10,
    seed:          int   = 42,
) -> dict:
    Path(splits_dir).mkdir(parents=True, exist_ok=True)

    # ── load all processed files ───────────────────────────────────────────────
    dfs = []
    for path in sorted(Path(processed_dir).glob("*.parquet")):
        df = pd.read_parquet(path)
        df["_source"] = path.stem
        dfs.append(df)
        logger.info(f"  Loaded {len(df):,} rows from {path.name}")

    if not dfs:
        raise RuntimeError(f"No processed parquet files found in {processed_dir}")

    merged = pd.concat(dfs, ignore_index=True)
    logger.info(f"Total before dedup: {len(merged):,}")

    # ── deduplicate on normalised text ─────────────────────────────────────────
    merged["_text_norm"] = merged["text"].str.lower().str.strip()
    merged = (merged
              .drop_duplicates(subset="_text_norm")
              .drop(columns="_text_norm")
              .reset_index(drop=True))
    logger.info(f"Total after dedup:  {len(merged):,}")

    # ── re-enforce NO_BIAS consistency ────────────────────────────────────────
    bias_cols = [l for l in LABELS if l != "NO_BIAS"]
    merged["NO_BIAS"] = (merged[bias_cols].sum(axis=1) == 0).astype(int)

    print_distribution(merged, "Full merged dataset")

    # ── stratified split ──────────────────────────────────────────────────────
    # Assign each row a primary label (rarest first, so rare classes propagate)
    label_freq  = merged[LABELS].sum()
    rare_first  = label_freq.sort_values().index.tolist()

    def primary_label(row):
        for lbl in rare_first:
            if row[lbl] == 1:
                return lbl
        return "NO_BIAS"

    merged["_strat"] = merged.apply(primary_label, axis=1)

    # Groups with < 3 samples can't be stratified — put them all in train
    counts      = merged["_strat"].value_counts()
    keep_strat  = counts[counts >= 3].index
    splittable  = merged[merged["_strat"].isin(keep_strat)]
    remainder   = merged[~merged["_strat"].isin(keep_strat)]

    test_ratio  = 1.0 - train_ratio - val_ratio

    train_df, temp_df = train_test_split(
        splittable,
        test_size  = val_ratio + test_ratio,
        stratify   = splittable["_strat"],
        random_state = seed,
    )
    val_df, test_df = train_test_split(
        temp_df,
        test_size    = test_ratio / (val_ratio + test_ratio),
        stratify     = temp_df["_strat"],
        random_state = seed,
    )

    train_df = pd.concat([train_df, remainder], ignore_index=True)

    # ── clean up helper cols and shuffle ──────────────────────────────────────
    drop_cols = ["_strat", "_source"]
    train_df  = train_df.drop(columns=drop_cols, errors="ignore").sample(frac=1, random_state=seed).reset_index(drop=True)
    val_df    = val_df.drop(columns=drop_cols,   errors="ignore").sample(frac=1, random_state=seed).reset_index(drop=True)
    test_df   = test_df.drop(columns=drop_cols,  errors="ignore").sample(frac=1, random_state=seed).reset_index(drop=True)

    # ── save ──────────────────────────────────────────────────────────────────
    train_path = Path(splits_dir) / "train.parquet"
    val_path   = Path(splits_dir) / "val.parquet"
    test_path  = Path(splits_dir) / "test.parquet"

    train_df.to_parquet(train_path, index=False)
    val_df.to_parquet(val_path,     index=False)
    test_df.to_parquet(test_path,   index=False)

    print_distribution(train_df, "Train split")
    print_distribution(val_df,   "Val split")

    logger.info(f"Splits saved → {splits_dir}")
    return {
        "train": str(train_path), "val": str(val_path), "test": str(test_path),
        "train_size": len(train_df), "val_size": len(val_df), "test_size": len(test_df),
    }


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    stats = merge_and_split()
    print(f"\nDone.  train={stats['train_size']:,}  val={stats['val_size']:,}  test={stats['test_size']:,}")
