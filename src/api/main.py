"""
HR Bias Detection API — FastAPI application.

Two-model pipeline:
  1. DeBERTa-v3-base  →  classify (labels + confidence scores)
  2. Llama 3.2 3B     →  explain  (natural language via Ollama)

Usage:
    uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

Endpoints:
    GET  /             → API info
    GET  /health       → model status
    GET  /labels       → list of bias labels
    POST /analyze      → analyse a single document
    POST /batch        → analyse multiple documents
    GET  /docs         → Swagger UI (auto-generated)
"""

import json
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

import torch
import yaml
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from src.api.schemas import (
    AnalyzeRequest, AnalyzeResponse,
    BatchRequest,   BatchResponse, BatchItemResponse,
    ExplanationResponse, HealthResponse,
)
from src.explainer import BiasExplainer
from src.model import build_model, get_device, load_checkpoint, load_tokenizer

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# ─── Global state ─────────────────────────────────────────────────────────────

_cfg        = None
_device     = None
_tokenizer  = None
_model      = None
_thresholds = None
_explainer  = None
_checkpoint_path = None


# ─── Startup / shutdown ───────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _cfg, _device, _tokenizer, _model, _thresholds, _explainer, _checkpoint_path

    logger.info("Loading config …")
    with open("configs/config.yaml") as f:
        _cfg = yaml.safe_load(f)

    _device    = get_device(_cfg["device"]["preferred"], _cfg["device"]["fallback"])
    _tokenizer = load_tokenizer(_cfg["model"]["name"])
    _model     = build_model(_cfg, _device)
    _model.eval()

    # Load checkpoint if available (after training completes)
    best_ckpt = Path(_cfg["outputs"]["best_model_dir"]) / "best.pt"
    if best_ckpt.exists():
        load_checkpoint(_model, str(best_ckpt), _device)
        _checkpoint_path = str(best_ckpt)
        logger.info(f"Checkpoint loaded: {best_ckpt}")
    else:
        logger.warning("No trained checkpoint found — using untrained model weights.")
        logger.warning(f"Train first: python -m src.train")

    # Load per-label thresholds if available
    thr_path = Path(_cfg["inference"]["threshold_file"])
    if thr_path.exists():
        with open(thr_path) as f:
            _thresholds = json.load(f)
        logger.info(f"Loaded {len(_thresholds)} per-label thresholds from {thr_path}")
    else:
        default_thr = _cfg["inference"]["default_threshold"]
        _thresholds = {l: default_thr for l in _cfg["labels"]}
        logger.info(f"Using default threshold {default_thr} for all labels")

    # Ollama explainer
    _explainer = BiasExplainer()
    logger.info("API ready.")

    yield

    logger.info("Shutting down.")


# ─── App ──────────────────────────────────────────────────────────────────────

app = FastAPI(
    title       = "HR Bias Detection API",
    description = "Detect and explain bias in HR and enterprise documents using DeBERTa-v3 + Llama 3.2",
    version     = "1.0.0",
    lifespan    = lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins     = ["*"],
    allow_credentials = True,
    allow_methods     = ["*"],
    allow_headers     = ["*"],
)


# ─── Inference helpers ────────────────────────────────────────────────────────

def _predict(text: str, override_threshold: float | None = None) -> dict:
    """Run DeBERTa on a single text. Returns labels + scores."""
    enc = _tokenizer(
        text,
        max_length    = _cfg["model"]["max_seq_len"],
        padding       = "max_length",
        truncation    = True,
        return_tensors= "pt",
    )
    input_ids  = enc["input_ids"].to(_device)
    attn_mask  = enc["attention_mask"].to(_device)

    with torch.no_grad():
        logits = _model(input_ids, attn_mask)
        probs  = torch.sigmoid(logits).cpu().float().squeeze()

    labels      = _cfg["labels"]
    all_scores  = {l: round(float(probs[i]), 4) for i, l in enumerate(labels)}
    no_bias_idx = _cfg.get("no_bias_index", labels.index("NO_BIAS"))

    # Apply per-label thresholds
    thr = override_threshold
    active = [
        l for i, l in enumerate(labels)
        if float(probs[i]) > (thr if thr is not None else _thresholds.get(l, 0.5))
    ]

    # NO_BIAS mutual exclusivity
    bias_active = [l for l in active if l != "NO_BIAS"]
    if bias_active:
        active = bias_active
    elif not active:
        active = ["NO_BIAS"]

    confidences = {l: all_scores[l] for l in active}
    return {
        "labels":      active,
        "confidences": confidences,
        "all_scores":  all_scores,
    }


def _get_explanation(text: str, labels: list, confidences: dict) -> ExplanationResponse | None:
    if not _explainer or not _explainer.is_available():
        return None
    bias_labels = [l for l in labels if l != "NO_BIAS"]
    if not bias_labels:
        return ExplanationResponse(
            text="No bias detected — no explanation needed.",
            legal_refs={}, model=_explainer.model
        )
    result = _explainer.explain(text, labels, confidences)
    return ExplanationResponse(
        text       = result["explanation"],
        legal_refs = result["legal_refs"],
        model      = result["model"],
        error      = result.get("error"),
    )


# ─── Routes ───────────────────────────────────────────────────────────────────

@app.get("/", tags=["Info"])
async def root():
    return {
        "name":        "HR Bias Detection API",
        "version":     "1.0.0",
        "docs":        "/docs",
        "health":      "/health",
        "endpoints":   ["/analyze", "/batch", "/labels"],
    }


@app.get("/health", response_model=HealthResponse, tags=["Info"])
async def health():
    best_ckpt = Path(_cfg["outputs"]["best_model_dir"]) / "best.pt"
    classifier_status = "loaded" if best_ckpt.exists() else "untrained"
    explainer_status  = "ready"  if (_explainer and _explainer.is_available()) else "unavailable"

    return HealthResponse(
        status           = "ok",
        classifier       = classifier_status,
        explainer        = explainer_status,
        classifier_model = _cfg["model"]["name"],
        explainer_model  = _explainer.model if _explainer else "none",
        checkpoint       = _checkpoint_path,
        labels           = _cfg["labels"],
        device           = str(_device),
    )


@app.get("/labels", tags=["Info"])
async def labels():
    return {
        "labels": _cfg["labels"],
        "count":  len(_cfg["labels"]),
        "thresholds": _thresholds,
    }


@app.post("/analyze", response_model=AnalyzeResponse, tags=["Analysis"])
async def analyze(request: AnalyzeRequest):
    t0 = time.time()

    if not _model:
        raise HTTPException(status_code=503, detail="Model not loaded yet.")

    pred = _predict(request.text, request.threshold)

    explanation = None
    if request.explain:
        explanation = _get_explanation(request.text, pred["labels"], pred["confidences"])

    elapsed_ms = round((time.time() - t0) * 1000, 1)

    return AnalyzeResponse(
        text              = request.text,
        document_type     = request.document_type,
        bias_detected     = pred["labels"] != ["NO_BIAS"],
        labels            = pred["labels"],
        confidences       = pred["confidences"],
        all_scores        = pred["all_scores"],
        explanation       = explanation,
        processing_time_ms= elapsed_ms,
    )


@app.post("/batch", response_model=BatchResponse, tags=["Analysis"])
async def batch(request: BatchRequest):
    t0 = time.time()

    if not _model:
        raise HTTPException(status_code=503, detail="Model not loaded yet.")
    if len(request.texts) > 100:
        raise HTTPException(status_code=400, detail="Maximum 100 texts per batch request.")

    results = []
    for i, text in enumerate(request.texts):
        pred = _predict(text)
        explanation = None
        if request.explain:
            explanation = _get_explanation(text, pred["labels"], pred["confidences"])

        results.append(BatchItemResponse(
            index         = i,
            text          = text,
            bias_detected = pred["labels"] != ["NO_BIAS"],
            labels        = pred["labels"],
            confidences   = pred["confidences"],
            explanation   = explanation,
        ))

    biased = sum(1 for r in results if r.bias_detected)
    elapsed_ms = round((time.time() - t0) * 1000, 1)

    return BatchResponse(
        total              = len(results),
        biased_count       = biased,
        clean_count        = len(results) - biased,
        results            = results,
        processing_time_ms = elapsed_ms,
    )
