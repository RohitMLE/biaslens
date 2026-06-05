"""
Pydantic request and response schemas for the Bias Detection API.
"""

from typing import Optional
from pydantic import BaseModel, Field


# ─── Request schemas ──────────────────────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    text:          str  = Field(..., min_length=5, description="Document text to analyse")
    document_type: str  = Field("general", description="Type: job_description | performance_review | interview_feedback | policy | internal_comms | legal | general")
    explain:       bool = Field(True,  description="Generate natural language explanation via LLM")
    threshold:     Optional[float] = Field(None, description="Override default threshold (0.0–1.0)")


class BatchRequest(BaseModel):
    texts:         list[str] = Field(..., min_length=1, max_length=100, description="List of texts (max 100)")
    document_type: str       = Field("general")
    explain:       bool      = Field(False, description="Explanations for batch (slower — set True only for small batches)")
    batch_size:    int       = Field(16, description="Internal batch size for classifier")


# ─── Response schemas ─────────────────────────────────────────────────────────

class ExplanationResponse(BaseModel):
    text:       str
    legal_refs: dict[str, str]
    model:      str
    error:      Optional[str] = None


class AnalyzeResponse(BaseModel):
    text:              str
    document_type:     str
    bias_detected:     bool
    labels:            list[str]
    confidences:       dict[str, float]
    all_scores:        dict[str, float]
    explanation:       Optional[ExplanationResponse] = None
    processing_time_ms: float


class BatchItemResponse(BaseModel):
    index:         int
    text:          str
    bias_detected: bool
    labels:        list[str]
    confidences:   dict[str, float]
    explanation:   Optional[ExplanationResponse] = None


class BatchResponse(BaseModel):
    total:             int
    biased_count:      int
    clean_count:       int
    results:           list[BatchItemResponse]
    processing_time_ms: float


class HealthResponse(BaseModel):
    status:           str
    classifier:       str           # loaded | untrained | error
    explainer:        str           # ready | unavailable
    classifier_model: str
    explainer_model:  str
    checkpoint:       Optional[str] = None
    labels:           list[str]
    device:           str
