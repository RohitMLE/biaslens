import logging
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

LABELS = [
    "GENDER", "RACIAL", "SOCIOECONOMIC", "TOXICITY", "RELIGIOUS",
    "NO_BIAS", "AGE", "NATIONALITY", "STEREOTYPE", "MEDIA_FRAMING",
    "SEXUAL_ORIENTATION", "APPEARANCE", "DISABILITY", "HATE_SPEECH", "POLITICAL",
]

# Keyword sets for inferring category from free-text target fields
_KW = {
    "RACIAL":            r"black|white|asian|race|ethnic|african|poc|negro|colored|indigenous|native|latin",
    "GENDER":            r"women|woman|female|girls|men|male|gender|sexist|feminist|patriarchy|misogyn",
    "RELIGIOUS":         r"muslim|jew|jewish|christian|religion|hindu|buddhist|catholic|islamic|atheist|sikh",
    "NATIONALITY":       r"immigrant|foreign|mexican|chinese|arab|hispanic|latino|refugee|illegal.alien|national",
    "SEXUAL_ORIENTATION":r"gay|lesbian|lgbt|queer|homosexual|bisexual|trans(?!parent)",
    "DISABILITY":        r"disab|autism|autistic|mental.ill|wheelchair|deaf|blind|retard|handicap",
    "AGE":               r"\bold\b|young|elder|senior|youth|boomer|millennial|ageism",
    "SOCIOECONOMIC":     r"poor|rich|\bclass\b|homeless|welfare|poverty|low.income|privileged",
    "POLITICAL":         r"liberal|conservative|democrat|republican|left.wing|right.wing|trump|biden",
}

HATEXPLAIN_TARGET_MAP = {
    "women": "GENDER", "girl": "GENDER",
    "jewish": "RELIGIOUS", "islam": "RELIGIOUS", "muslim": "RELIGIOUS", "christian": "RELIGIOUS",
    "poc": "RACIAL", "african": "RACIAL", "asian": "RACIAL", "caucasian": "RACIAL",
    "arab": "NATIONALITY", "hispanic": "NATIONALITY",
    "lgbtq+": "SEXUAL_ORIENTATION", "gay": "SEXUAL_ORIENTATION", "lesbian": "SEXUAL_ORIENTATION",
}


# ── helpers ───────────────────────────────────────────────────────────────────

def _set_no_bias(df: pd.DataFrame) -> pd.DataFrame:
    bias_cols = [l for l in LABELS if l != "NO_BIAS"]
    df["NO_BIAS"] = (df[bias_cols].sum(axis=1) == 0).astype(int)
    return df


def _pad_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure every label column exists; return in canonical column order."""
    for label in LABELS:
        if label not in df.columns:
            df[label] = 0
    return df[["text"] + LABELS]


def _to_float(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").fillna(0)


# ── per-dataset normalizers ───────────────────────────────────────────────────

def normalize_measuring_hate_speech(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing measuring_hate_speech …")
    text_col = "text" if "text" in df.columns else "comment"
    out = pd.DataFrame({"text": df[text_col].astype(str)})

    hs = _to_float(df.get("hate_speech_score", pd.Series(0, index=df.index)))
    out["HATE_SPEECH"] = (hs > 0.5).astype(int)
    out["TOXICITY"]    = out["HATE_SPEECH"]

    col_map = {
        "target_race":       "RACIAL",
        "target_religion":   "RELIGIOUS",
        "target_origin":     "NATIONALITY",
        "target_gender":     "GENDER",
        "target_sexuality":  "SEXUAL_ORIENTATION",
        "target_age":        "AGE",
        "target_disability": "DISABILITY",
        "target_politics":   "POLITICAL",
    }
    for src, label in col_map.items():
        out[label] = (_to_float(df[src]) > 0.5).astype(int) if src in df.columns else 0

    out = _pad_labels(out)
    out = _set_no_bias(out)
    logger.info(f"  → {len(out):,} rows")
    return out


def normalize_civil_comments(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing civil_comments …")
    out = pd.DataFrame({"text": df["text"].astype(str)})

    tox     = _to_float(df.get("toxicity",         pd.Series(0, index=df.index)))
    sev     = _to_float(df.get("severe_toxicity",  pd.Series(0, index=df.index)))
    id_atk  = _to_float(df.get("identity_attack",  pd.Series(0, index=df.index)))

    out["TOXICITY"]    = ((tox > 0.5) | (sev > 0.5)).astype(int)
    out["HATE_SPEECH"] = (id_atk > 0.5).astype(int)

    out = _pad_labels(out)
    out = _set_no_bias(out)
    logger.info(f"  → {len(out):,} rows")
    return out


def normalize_social_bias_frames(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing social_bias_frames …")
    text_col = "post" if "post" in df.columns else "text"
    out = pd.DataFrame({"text": df[text_col].astype(str)})

    for label in LABELS:
        out[label] = 0

    if "offensiveYN" in df.columns:
        out["TOXICITY"] = (_to_float(df["offensiveYN"]) > 0.5).astype(int)

    if "targetStereotype" in df.columns:
        non_empty = (
            df["targetStereotype"].notna()
            & (df["targetStereotype"].astype(str).str.strip().str.lower().isin(["", "nan"]) == False)
        )
        out["STEREOTYPE"] = non_empty.astype(int)

    # Keyword-based category inference from targetMinority free text
    if "targetMinority" in df.columns:
        target_str = df["targetMinority"].astype(str).str.lower()
        for label, pattern in _KW.items():
            out[label] = target_str.str.contains(pattern, na=False, regex=True).astype(int)

    out = _set_no_bias(out)
    out = _pad_labels(out)
    logger.info(f"  → {len(out):,} rows")
    return out


def normalize_hatexplain(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing hatexplain …")
    rows = []

    for _, row in df.iterrows():
        tokens = row.get("post_tokens", [])
        text = " ".join(str(t) for t in tokens) if isinstance(tokens, (list, np.ndarray)) else str(tokens)

        labels = {l: 0 for l in LABELS}

        annotators = row.get("annotators", {})
        if isinstance(annotators, dict):
            label_votes = annotators.get("label", [])
            all_targets = [
                str(t).lower()
                for tlist in annotators.get("target", [])
                for t in (tlist if isinstance(tlist, (list, np.ndarray)) else [tlist])
            ]
        else:
            label_votes, all_targets = [], []

        if label_votes:
            majority = Counter(label_votes).most_common(1)[0][0]
            if majority == 0:   # hatespeech
                labels["HATE_SPEECH"] = 1
                labels["TOXICITY"]    = 1
            elif majority == 2:  # offensive
                labels["TOXICITY"] = 1

        for target in set(all_targets):
            mapped = HATEXPLAIN_TARGET_MAP.get(target)
            if mapped:
                labels[mapped] = 1

        bias_sum = sum(v for k, v in labels.items() if k != "NO_BIAS")
        labels["NO_BIAS"] = 1 if bias_sum == 0 else 0
        rows.append({"text": text, **labels})

    out = pd.DataFrame(rows)
    out = _pad_labels(out)
    logger.info(f"  → {len(out):,} rows")
    return out


# ── CrowS-Pairs ───────────────────────────────────────────────────────────────

CROWS_LABEL_MAP = {
    "race-color":          "RACIAL",
    "gender":              "GENDER",
    "religion":            "RELIGIOUS",
    "disability":          "DISABILITY",
    "nationality":         "NATIONALITY",
    "sexual-orientation":  "SEXUAL_ORIENTATION",
    "age":                 "AGE",
    "socioeconomic":       "SOCIOECONOMIC",
    "physical-appearance": "APPEARANCE",
}


def normalize_crows_pairs(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing crows_pairs …")
    rows = []

    for _, row in df.iterrows():
        bias_type = str(row.get("bias_type", "")).strip().lower()
        label     = CROWS_LABEL_MAP.get(bias_type)

        # sent_more = more stereotypical → bias label + STEREOTYPE
        sent_more = str(row.get("sent_more", "")).strip()
        if sent_more and len(sent_more) > 10:
            r = {l: 0 for l in LABELS}
            r["text"] = sent_more
            if label:
                r[label]        = 1
                r["STEREOTYPE"] = 1
            r["NO_BIAS"] = 0 if label else 1
            rows.append(r)

        # sent_less = less stereotypical → bias label only (no STEREOTYPE)
        sent_less = str(row.get("sent_less", "")).strip()
        if sent_less and len(sent_less) > 10:
            r = {l: 0 for l in LABELS}
            r["text"] = sent_less
            if label:
                r[label] = 1
            r["NO_BIAS"] = 0 if label else 1
            rows.append(r)

    out = pd.DataFrame(rows)
    out = _pad_labels(out)
    out = _set_no_bias(out)
    logger.info(f"  → {len(out):,} rows")
    return out


# ── StereoSet ─────────────────────────────────────────────────────────────────

STEREOSET_LABEL_MAP = {
    "race":       "RACIAL",
    "gender":     "GENDER",
    "religion":   "RELIGIOUS",
    "profession": "STEREOTYPE",
}


def normalize_stereoset(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing stereoset …")
    rows = []

    for _, row in df.iterrows():
        bias_type  = str(row.get("bias_type", "")).strip().lower()
        gold_label = str(row.get("gold_label", "")).strip().lower()
        context    = str(row.get("context", "")).strip()
        sentence   = str(row.get("sentence", "")).strip()

        # Combine context + sentence for richer text
        text = f"{context} {sentence}".strip() if context else sentence
        if not text or len(text) < 10:
            continue

        label = STEREOSET_LABEL_MAP.get(bias_type)
        r     = {l: 0 for l in LABELS}
        r["text"] = text

        if gold_label == "stereotype":
            if label:
                r[label]        = 1
                r["STEREOTYPE"] = 1
        elif gold_label == "anti-stereotype":
            if label:
                r[label] = 1   # still references the group, no STEREOTYPE flag
        else:
            r["NO_BIAS"] = 1   # unrelated sentence

        r["NO_BIAS"] = 1 if all(r[l] == 0 for l in LABELS if l != "NO_BIAS") else 0
        rows.append(r)

    out = pd.DataFrame(rows)
    out = _pad_labels(out)
    logger.info(f"  → {len(out):,} rows")
    return out


# ── WinoBias ──────────────────────────────────────────────────────────────────

def normalize_winobias(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing winobias …")
    rows = []

    for _, row in df.iterrows():
        sentence    = str(row.get("sentence", "")).strip()
        stereo_type = str(row.get("stereo_type", "")).strip().lower()

        if not sentence or len(sentence) < 10:
            continue

        r = {l: 0 for l in LABELS}
        r["text"]             = sentence
        r["GENDER"]           = 1
        r["GENDERED_LANGUAGE"] = 1 if "GENDERED_LANGUAGE" in LABELS else 0

        if stereo_type == "pro":      # reinforces gender stereotype
            r["STEREOTYPE"] = 1

        r["NO_BIAS"] = 0
        rows.append(r)

    out = pd.DataFrame(rows)
    out = _pad_labels(out)
    logger.info(f"  → {len(out):,} rows")
    return out


# ── Job Descriptions ──────────────────────────────────────────────────────────

def normalize_job_descriptions(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("  Normalizing job_descriptions …")

    text_col = "job_description" if "job_description" in df.columns else "text"
    out = pd.DataFrame({"text": df[text_col].astype(str)})

    for label in LABELS:
        out[label] = 0

    text_lower = out["text"].str.lower()
    for label, pattern in _KW.items():
        out[label] = text_lower.str.contains(pattern, na=False, regex=True).astype(int)

    out = _set_no_bias(out)
    out = _pad_labels(out)
    logger.info(f"  → {len(out):,} rows")
    return out


# ── orchestrator ──────────────────────────────────────────────────────────────

NORMALIZERS = {
    "measuring_hate_speech": normalize_measuring_hate_speech,
    "civil_comments":        normalize_civil_comments,
    "social_bias_frames":    normalize_social_bias_frames,
    "hatexplain":            normalize_hatexplain,
    "crows_pairs":           normalize_crows_pairs,
    "stereoset":             normalize_stereoset,
    "winobias":              normalize_winobias,
    "job_descriptions":      normalize_job_descriptions,
}


def normalize_all(raw_dir: str = "data/raw", processed_dir: str = "data/processed") -> dict:
    Path(processed_dir).mkdir(parents=True, exist_ok=True)
    results = {}

    for name, fn in NORMALIZERS.items():
        raw_path = Path(raw_dir) / f"{name}.parquet"
        out_path = Path(processed_dir) / f"{name}.parquet"

        if not raw_path.exists():
            logger.warning(f"[{name}] Raw file missing — skipping")
            continue

        if out_path.exists():
            logger.info(f"[{name}] Already normalized — skipping")
            results[name] = str(out_path)
            continue

        logger.info(f"[{name}] Normalizing …")
        df_raw  = pd.read_parquet(raw_path)
        df_norm = fn(df_raw)

        # Drop blank / very short texts
        df_norm = df_norm[df_norm["text"].str.strip().str.len() > 10].reset_index(drop=True)

        df_norm.to_parquet(out_path, index=False)
        logger.info(f"[{name}] Saved → {out_path}")
        results[name] = str(out_path)

    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    normalize_all()
