"""
Bias Explanation Generator using GPT-4o-mini via OpenAI API.

Takes DeBERTa classification output (labels + confidence scores)
and generates a natural language explanation of:
  1. Which specific phrases are biased
  2. Why they are biased
  3. Legal frameworks violated
  4. Suggested rewrites
"""

import logging
import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gpt-4o-mini"

# ─── Legal framework reference per label ─────────────────────────────────────

LEGAL_REFS = {
    "GENDER":             "Title VII of the Civil Rights Act (US) / Equality Act 2010 (UK) — sex discrimination",
    "RACIAL":             "Title VII of the Civil Rights Act (US) / Equality Act 2010 (UK) — race discrimination",
    "AGE":                "Age Discrimination in Employment Act — ADEA (US) / Equality Act 2010 (UK)",
    "DISABILITY":         "Americans with Disabilities Act — ADA (US) / Equality Act 2010 (UK)",
    "RELIGIOUS":          "Title VII of the Civil Rights Act (US) / Equality Act 2010 (UK) — religion",
    "SEXUAL_ORIENTATION": "Bostock v. Clayton County 2020 (US) / Equality Act 2010 (UK)",
    "NATIONALITY":        "Immigration Reform and Control Act (US) / Equality Act 2010 (UK) — national origin",
    "SOCIOECONOMIC":      "EEOC adverse impact doctrine — indirect discrimination",
    "GENDERED_LANGUAGE":  "Research: Gaucher et al. 2011 — gendered wording reduces applicant diversity by up to 40%",
    "STEREOTYPE":         "EEOC guidance on stereotyping — Title VII / Equality Act 2010",
    "MICROAGGRESSION":    "Hostile work environment claims under Title VII",
    "CREDENTIAL_BIAS":    "EEOC adverse impact doctrine — unnecessary job requirements",
    "MEDIA_FRAMING":      "Editorial bias standards / journalistic ethics",
    "APPEARANCE":         "Weight discrimination laws — Michigan, NYC; ADA for some conditions",
    "HATE_SPEECH":        "Title VII — hostile work environment",
    "POLITICAL":          "State-level political discrimination laws (varies by jurisdiction)",
    "TOXICITY":           "Title VII — hostile work environment / workplace harassment law",
}

# ─── System prompt ────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """\
You are an expert HR bias analyst and employment law specialist.
Your role is to explain why specific HR text contains bias in a clear, professional, and actionable way.
Always identify the exact phrases that are problematic. Be concise and specific.
Use plain English — avoid jargon. Your audience is HR professionals, not lawyers.\
"""

# ─── Prompt builder ───────────────────────────────────────────────────────────

def _build_prompt(text: str, labels: list[str], confidences: dict) -> str:
    label_lines = "\n".join(
        f"  - {l}  (confidence: {confidences.get(l, 0):.0%})"
        for l in labels if l != "NO_BIAS"
    )
    legal_lines = "\n".join(
        f"  - {l}: {LEGAL_REFS.get(l, 'General bias principle')}"
        for l in labels if l != "NO_BIAS"
    )

    return f"""\
A bias detection AI flagged the following HR document text:

TEXT:
"{text}"

BIAS TYPES DETECTED:
{label_lines}

RELEVANT LEGAL FRAMEWORKS:
{legal_lines}

You MUST respond with EXACTLY these four numbered sections in this order. Do not skip any section.

1. BIASED PHRASES
Quote each exact word or phrase from the text that is problematic. State which bias type it represents. Use bullet points.

2. WHY IT IS BIASED
Explain clearly and specifically why each quoted phrase is biased. Reference the bias type. Use bullet points.

3. LEGAL RISK
State the specific legal risk this creates for the organisation under the laws listed above. Be concrete.

4. SUGGESTED REWRITE
Write a complete, bias-free version of the original text. Preserve the intent but remove all biased language.

Important: Start each section with the exact heading shown (e.g. "1. BIASED PHRASES"). Be concise and professional.\
"""


# ─── Explainer class ──────────────────────────────────────────────────────────

class BiasExplainer:
    def __init__(
        self,
        model:       str   = DEFAULT_MODEL,
        temperature: float = 0.3,
        max_tokens:  int   = 700,
    ):
        self.model       = model
        self.temperature = temperature
        self.max_tokens  = max_tokens
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            logger.error("OPENAI_API_KEY not set in environment / .env file")
            self._client = None
        else:
            self._client = OpenAI(api_key=api_key)
            logger.info(f"BiasExplainer ready — model: {self.model}")

    def is_available(self) -> bool:
        return self._client is not None

    def explain(
        self,
        text:        str,
        labels:      list[str],
        confidences: dict,
    ) -> dict:
        """
        Generate a natural language explanation for detected bias via GPT.

        Returns:
            {
                "explanation": str,      — full structured explanation
                "legal_refs":  dict,     — {label: legal_framework}
                "model":       str,      — model used
                "error":       str|None,
            }
        """
        bias_labels = [l for l in labels if l != "NO_BIAS"]

        if not bias_labels:
            return {
                "explanation": "No bias detected in this text.",
                "legal_refs":  {},
                "model":       self.model,
                "error":       None,
            }

        if not self._client:
            msg = "OpenAI client not initialised — check OPENAI_API_KEY in .env"
            return {"explanation": msg, "legal_refs": {}, "model": self.model, "error": msg}

        prompt = _build_prompt(text, bias_labels, confidences)

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system",  "content": SYSTEM_PROMPT},
                    {"role": "user",    "content": prompt},
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
            explanation = response.choices[0].message.content.strip()

            return {
                "explanation": explanation,
                "legal_refs":  {l: LEGAL_REFS[l] for l in bias_labels if l in LEGAL_REFS},
                "model":       self.model,
                "error":       None,
            }

        except Exception as e:
            msg = f"GPT explanation failed: {str(e)}"
            logger.error(msg)
            return {"explanation": msg, "legal_refs": {}, "model": self.model, "error": msg}


# ─── Pretty print ─────────────────────────────────────────────────────────────

def print_explanation(result: dict) -> None:
    print(f"\n{'─'*60}")
    if result.get("error"):
        print(f"  Error: {result['error']}")
        return
    print(result["explanation"])
    if result.get("legal_refs"):
        print(f"\n{'─'*60}")
        print("  Legal References:")
        for label, ref in result["legal_refs"].items():
            print(f"    {label:<22} {ref}")
    print(f"{'─'*60}")
    print(f"  Generated by: {result.get('model', 'unknown')}")
    print()
