"""
generate_ppt.py  —  BiasLens Presentation  |  Harbinger Group Theme
Exact visual match to: Airtable Data Analysis Agent (1).pptx
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml import parse_xml
from lxml import etree
import shutil, datetime

# ── Harbinger palette (exact from theme XML) ──────────────────────────────────
BG        = RGBColor(0x1D, 0x35, 0x57)   # #1D3557 dark navy (title slide bg)
BG2       = RGBColor(0x16, 0x27, 0x43)   # slightly darker for cards
BG3       = RGBColor(0x0E, 0x28, 0x41)   # #0E2841 deepest navy
NAVY      = RGBColor(0x0E, 0x28, 0x41)
BLUE      = RGBColor(0x15, 0x60, 0x82)   # accent1
CYAN      = RGBColor(0x0F, 0x9E, 0xD5)   # accent4
ORANGE    = RGBColor(0xE9, 0x71, 0x32)   # accent2
GREEN     = RGBColor(0x19, 0x6B, 0x24)   # accent3
RED       = RGBColor(0xE6, 0x39, 0x46)   # #E63946 exact Harbinger red underline
WHITE     = RGBColor(0xFF, 0xFF, 0xFF)
OFFWHITE  = RGBColor(0xE8, 0xEE, 0xF8)
MUTED     = RGBColor(0xA0, 0xB4, 0xD0)   # muted blue-grey for subtitles
CARD_BG   = RGBColor(0x24, 0x3E, 0x5E)   # card background on dark
CARD_BG2  = RGBColor(0x1A, 0x2E, 0x4A)   # alternate card
GREEN_LT  = RGBColor(0x2D, 0xA8, 0x5E)
RED_LT    = RGBColor(0xFF, 0x6B, 0x6B)

# Images from Harbinger reference PPTX
WAVY_IMG  = '/tmp/harbinger_media/image1.png'   # wavy decorative shape (640×1280)
LOGO_IMG  = '/tmp/harbinger_media/image3.png'   # Harbinger Group logo (2500×817)

W = Inches(13.33)
H = Inches(7.5)

# ── Base presentation from Harbinger template ─────────────────────────────────
_TEMPLATE = '/Users/Rohit.Singh/Downloads/Airtable Data Analysis Agent (1).pptx'
_TMP      = '/tmp/biaslens_base.pptx'
shutil.copy(_TEMPLATE, _TMP)
prs = Presentation(_TMP)

# Remove all template slides
_NS_R     = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_sldIdLst = prs.slides._sldIdLst
while len(_sldIdLst) > 0:
    _sld = _sldIdLst[0]
    _rId = _sld.get(f'{{{_NS_R}}}id')
    prs.slides.part.drop_rel(_rId)
    _sldIdLst.remove(_sld)

prs.slide_width  = W
prs.slide_height = H


# ═══════════════════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def blank_slide():
    return prs.slides.add_slide(prs.slide_layouts[6])  # blank

def rect(slide, x, y, w, h, fill):
    sp = slide.shapes.add_shape(1, x, y, w, h)
    sp.line.fill.background()
    sp.fill.solid()
    sp.fill.fore_color.rgb = fill
    return sp

def txt(slide, text, x, y, w, h,
        font="Aptos Display", size=18, bold=False, italic=False,
        color=WHITE, align=PP_ALIGN.LEFT, wrap=True):
    txb = slide.shapes.add_textbox(x, y, w, h)
    tf  = txb.text_frame
    tf.word_wrap = wrap
    p   = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text       = text
    run.font.name  = font
    run.font.size  = Pt(size)
    run.font.bold  = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return txb

def add_para(tf, text, font="Aptos", size=15, bold=False, italic=False,
             color=OFFWHITE, align=PP_ALIGN.LEFT, level=0):
    p   = tf.add_paragraph()
    p.level     = level
    p.alignment = align
    run = p.add_run()
    run.text        = text
    run.font.name   = font
    run.font.size   = Pt(size)
    run.font.bold   = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return p

def pic(slide, path, x, y, w, h):
    return slide.shapes.add_picture(path, x, y, w, h)

def hline(slide, x, y, w, color=RED, thickness_pt=6):
    """Horizontal accent line (connector style via thin rect)."""
    rect(slide, x, y, w, Pt(thickness_pt), color)

def add_table(slide, x, y, w, h, rows, cols):
    return slide.shapes.add_table(rows, cols, x, y, w, h).table

def style_cell(cell, text, bg=None, font_color=WHITE,
               size=13, bold=False, align=PP_ALIGN.CENTER, font="Aptos"):
    cell.text = ""
    p   = cell.text_frame.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text           = text
    run.font.name      = font
    run.font.size      = Pt(size)
    run.font.bold      = bold
    run.font.color.rgb = font_color
    if bg is not None:
        tc   = cell._tc
        tcPr = tc.get_or_add_tcPr()
        sf   = parse_xml(
            f'<a:solidFill xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f'<a:srgbClr val="{bg:06X}"/></a:solidFill>')
        for old in tcPr.findall(qn('a:solidFill')):
            tcPr.remove(old)
        tcPr.insert(0, sf)


def dark_bg(slide):
    """Full-slide dark navy background."""
    rect(slide, 0, 0, W, H, BG)


def slide_header(slide, title, page_num, total=13, subtitle=None):
    """White title + red underline + page number, on dark bg."""
    # Title
    txt(slide, title,
        Inches(0.55), Inches(0.32), Inches(11.5), Inches(0.72),
        font="Aptos Display", size=30, bold=True, color=WHITE)
    # Red underline
    hline(slide, Inches(0.55), Inches(1.07), Inches(1.2), RED, thickness_pt=5)
    # Subtitle
    if subtitle:
        txt(slide, subtitle,
            Inches(0.55), Inches(1.15), Inches(11.2), Inches(0.38),
            font="Aptos", size=14, color=MUTED, italic=True)
    # Page number top-right
    txt(slide, f"{page_num} / {total}",
        Inches(12.1), Inches(0.32), Inches(1.1), Inches(0.38),
        font="Aptos", size=12, color=MUTED, align=PP_ALIGN.RIGHT)


def harbinger_footer(slide):
    """Bottom footer: ©2025 Harbinger Group | www.harbingergroup.com"""
    hline(slide, 0, H - Inches(0.38), W, BLUE, thickness_pt=3)
    txt(slide, "©2025 Harbinger Group  |  www.harbingergroup.com",
        Inches(0), H - Inches(0.34), W, Inches(0.3),
        font="Aptos", size=10, color=MUTED, align=PP_ALIGN.CENTER)


def card(slide, x, y, w, h, bg=CARD_BG):
    return rect(slide, x, y, w, h, bg)


def kpi_card(slide, x, y, w, h, value, label, val_color=CYAN):
    card(slide, x, y, w, h, CARD_BG)
    rect(slide, x, y, w, Inches(0.04), val_color)       # top accent stripe
    txt(slide, value, x, y + Inches(0.12), w, Inches(0.62),
        font="Aptos Display", size=26, bold=True,
        color=val_color, align=PP_ALIGN.CENTER)
    txt(slide, label, x, y + Inches(0.7), w, Inches(0.5),
        font="Aptos", size=11, color=MUTED, align=PP_ALIGN.CENTER)


def bullet_list(slide, items, x, y, w, h, size=14):
    txb = slide.shapes.add_textbox(x, y, w, h)
    tf  = txb.text_frame
    tf.word_wrap = True
    first = True
    for item in items:
        lv  = item.get("level", 0)
        tx  = item.get("text", "")
        sz  = item.get("size", size)
        col = item.get("color", OFFWHITE)
        bld = item.get("bold", False)
        itl = item.get("italic", False)
        if first:
            p = tf.paragraphs[0]; first = False
        else:
            p = tf.add_paragraph()
        p.level = lv
        run = p.add_run()
        run.text           = tx
        run.font.name      = "Aptos"
        run.font.size      = Pt(sz)
        run.font.bold      = bld
        run.font.italic    = itl
        run.font.color.rgb = col
    return txb


# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 1 — TITLE
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)

# Wavy decorative graphic (left side, full height) — exact position from ref
pic(sl, WAVY_IMG, Inches(2.24), Inches(0), Inches(3.75), Inches(7.5))

# Harbinger Group logo (centered-right) — exact position from ref
pic(sl, LOGO_IMG, Inches(5.56), Inches(2.63), Inches(2.21), Inches(0.72))

# Main title — centered
txt(sl, "BiasLens",
    Inches(1.5), Inches(3.5), Inches(10.3), Inches(1.1),
    font="Aptos Display", size=64, bold=True,
    color=WHITE, align=PP_ALIGN.CENTER)

# Red underline below title (exact from ref)
hline(sl, Inches(6.16), Inches(4.43), Inches(1.0), RED, thickness_pt=8)

# Subtitle
txt(sl, "AI-Powered HR Bias Detection Platform",
    Inches(1.5), Inches(4.6), Inches(10.3), Inches(0.5),
    font="Aptos Display", size=20, bold=False,
    color=MUTED, align=PP_ALIGN.CENTER)

# Footer
harbinger_footer(sl)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 2 — AGENDA
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Agenda", 2, subtitle="What we'll cover today")
harbinger_footer(sl)

agenda = [
    ("01", "Product Overview & USP",          "What BiasLens does and why it matters"),
    ("02", "The Bias Problem in HR",           "Scale, risk, and legal exposure"),
    ("03", "Data Strategy",                    "53,000+ labelled HR examples across 4 layers"),
    ("04", "Model Architecture",               "DeBERTa-v3 fine-tuning & training strategy"),
    ("05", "Training & Performance",           "Epoch-by-epoch results + threshold tuning"),
    ("06", "Benchmark: BiasLens vs GPT-4o",    "Head-to-head on 200 real HR documents"),
    ("07", "Live Demo Results",                "25 HR documents, 5 types"),
    ("08", "Technology Architecture",          "API, UI and deployment stack"),
    ("09", "Roadmap",                          "What comes after epoch 5"),
]

for i, (num, title, sub) in enumerate(agenda):
    y   = Inches(1.52 + i * 0.555)
    col = CYAN if i % 2 == 0 else BLUE
    rect(sl, Inches(0.45), y, Inches(0.46), Inches(0.44), col)
    txt(sl, num,  Inches(0.45), y + Inches(0.05), Inches(0.46), Inches(0.34),
        font="Aptos Display", size=13, bold=True,
        color=WHITE, align=PP_ALIGN.CENTER)
    txt(sl, title, Inches(1.02), y + Inches(0.05), Inches(5.0), Inches(0.35),
        font="Aptos", size=14, bold=True, color=WHITE)
    txt(sl, sub,   Inches(6.15), y + Inches(0.07), Inches(7.0), Inches(0.32),
        font="Aptos", size=12, italic=True, color=MUTED)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 3 — PRODUCT OVERVIEW & USP
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Product Overview & Unique Selling Points", 3,
             subtitle="Why BiasLens outperforms every alternative")
harbinger_footer(sl)

# Left panel
card(sl, Inches(0.4), Inches(1.55), Inches(6.0), Inches(5.6), CARD_BG)
rect(sl, Inches(0.4), Inches(1.55), Inches(6.0), Inches(0.04), CYAN)
txt(sl, "What is BiasLens?",
    Inches(0.55), Inches(1.65), Inches(5.7), Inches(0.42),
    font="Aptos Display", size=18, bold=True, color=WHITE)

usps = [
    ("→", "Real-time scanning",     "Analyses any HR document in under 100ms"),
    ("→", "15 bias categories",     "Gender, Race, Age, Disability, Religion and 10 more"),
    ("→", "Legal reference engine", "Maps to ADEA, ADA, Title VII, Equality Act"),
    ("→", "Domain-specific AI",     "Trained only on HR documents — not generic text"),
    ("→", "On-premise deployment",  "Data never leaves your org — GDPR compliant"),
    ("→", "Audit trail ready",      "Every document scored, timestamped, exportable"),
]
for i, (ic, title, sub) in enumerate(usps):
    y = Inches(2.15 + i * 0.8)
    txt(sl, ic, Inches(0.55), y, Inches(0.28), Inches(0.38),
        font="Aptos", size=16, bold=True, color=CYAN)
    txt(sl, title, Inches(0.88), y, Inches(5.3), Inches(0.3),
        font="Aptos", size=13, bold=True, color=WHITE)
    txt(sl, sub, Inches(0.88), y + Inches(0.3), Inches(5.3), Inches(0.35),
        font="Aptos", size=12, italic=False, color=MUTED)

# Right panel
card(sl, Inches(6.72), Inches(1.55), Inches(6.21), Inches(5.6), CARD_BG2)
rect(sl, Inches(6.72), Inches(1.55), Inches(6.21), Inches(0.04), ORANGE)
txt(sl, "How We Beat the Alternatives",
    Inches(6.87), Inches(1.65), Inches(5.9), Inches(0.42),
    font="Aptos Display", size=18, bold=True, color=WHITE)

comparisons = [
    ("vs Manual HR Review",  "Consistent, scalable, 1000× faster, zero fatigue"),
    ("vs Generic LLMs",      "+21.2% F1 accuracy, deterministic, no hallucination"),
    ("vs Rule-based tools",  "Catches subtle contextual bias — not just keywords"),
    ("vs GPT-4o API",        "63× faster · $0/doc vs ~$0.005 · fully private"),
    ("vs Competitor SaaS",   "15 labels vs typically 3-5; HR-specific training data"),
]
for i, (vs, desc) in enumerate(comparisons):
    y = Inches(2.15 + i * 0.95)
    rect(sl, Inches(6.87), y, Inches(2.3), Inches(0.36), BLUE)
    txt(sl, vs, Inches(6.92), y + Inches(0.04), Inches(2.25), Inches(0.3),
        font="Aptos", size=12, bold=True, color=WHITE)
    txt(sl, desc, Inches(6.87), y + Inches(0.4), Inches(5.9), Inches(0.44),
        font="Aptos", size=12, color=OFFWHITE)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 4 — THE BIAS PROBLEM
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "The Bias Problem in HR", 4,
             subtitle="The scale of risk most organisations are unaware of")
harbinger_footer(sl)

stats = [
    ("67%",    "of job descriptions contain\nat least one gender-biased phrase",    CYAN),
    ("$217M+", "average cost of a workplace\nbias lawsuit in the US",               RED),
    ("40%",    "of discrimination claims relate\nto hiring & performance reviews",  ORANGE),
    ("0%",     "of HR teams manually scan\nevery document for bias",                GREEN_LT),
]
for i, (val, lbl, col) in enumerate(stats):
    x = Inches(0.4 + i * 3.22)
    card(sl, x, Inches(1.55), Inches(3.05), Inches(2.05), CARD_BG)
    rect(sl, x, Inches(1.55), Inches(3.05), Inches(0.04), col)
    txt(sl, val, x, Inches(1.67), Inches(3.05), Inches(0.78),
        font="Aptos Display", size=38, bold=True, color=col, align=PP_ALIGN.CENTER)
    txt(sl, lbl, x, Inches(2.42), Inches(3.05), Inches(0.72),
        font="Aptos", size=12, color=OFFWHITE, align=PP_ALIGN.CENTER)

txt(sl, "Where bias hides in your organisation:",
    Inches(0.4), Inches(3.82), Inches(12.5), Inches(0.42),
    font="Aptos Display", size=17, bold=True, color=WHITE)

pain_points = [
    ("Job Descriptions",        "Gendered language, socioeconomic assumptions, physical requirements"),
    ("Performance Reviews",     "Stereotype reinforcement, age bias, appearance commentary"),
    ("Interview Feedback",      "Racial and nationality assumptions, religious bias, gender penalty"),
    ("Company Policies",        "Disability exclusion, socioeconomic barriers, orientation bias"),
    ("Internal Communications", "Tone, framing and stereotype language that goes unnoticed"),
]
for i, (area, desc) in enumerate(pain_points):
    x = Inches(0.4 + (i % 3) * 4.3)
    y = Inches(4.3 + (i // 3) * 1.0)
    card(sl, x, y, Inches(4.1), Inches(0.88), CARD_BG)
    rect(sl, x, y, Inches(0.1), Inches(0.88), ORANGE)
    txt(sl, area, x + Inches(0.18), y + Inches(0.07), Inches(3.8), Inches(0.3),
        font="Aptos", size=13, bold=True, color=WHITE)
    txt(sl, desc, x + Inches(0.18), y + Inches(0.38), Inches(3.8), Inches(0.44),
        font="Aptos", size=11, color=MUTED)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 5 — DATA STRATEGY
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Data Strategy", 5,
             subtitle="Four-layer approach to building 53,000+ labelled HR examples")
harbinger_footer(sl)

layers = [
    (CYAN,   "Layer 1", "Real-world HR Datasets",
     ["Measuring Hate Speech — 22,584 rows",
      "Job Descriptions dataset — 5,800+",
      "CrowS-Pairs — 1,508 stereotype pairs",
      "StereoSet — 2,106 intrasentence examples",
      "WinoBias — gender co-reference dataset"]),
    (BLUE,   "Layer 2", "Template-Based Synthetic",
     ["GENDER / STEREOTYPE — 30,000 examples",
      "RACIAL / RELIGIOUS — EEC-style 8,640",
      "AGE — 30 templates, 2,200+ examples",
      "DISABILITY — 30 templates, 880+",
      "APPEARANCE / SOCIOECONOMIC — 25+ each"]),
    (ORANGE, "Layer 3", "Gap Label Augmentation",
     ["Identified under-represented labels",
      "APPEARANCE: 126 → 2,285 examples",
      "DISABILITY: 1,253 → 2,130+ examples",
      "SOCIOECONOMIC expanded to 2,563",
      "Per-label pos_weight in loss function"]),
    (GREEN_LT,"Layer 4","Normalisation & Schema",
     ["Unified 15-label binary schema",
      "Parquet format for all splits",
      "Deterministic 80/10/10 stratified split",
      "Train 42,595 · Val 5,324 · Test 5,325",
      "Per-label support verified pre-training"]),
]

for i, (col, num, title, bullets) in enumerate(layers):
    x = Inches(0.35 + i * 3.24)
    card(sl, x, Inches(1.55), Inches(3.1), Inches(5.6), CARD_BG)
    rect(sl, x, Inches(1.55), Inches(3.1), Inches(0.04), col)
    txt(sl, num, x + Inches(0.12), Inches(1.63), Inches(0.8), Inches(0.28),
        font="Aptos", size=10, bold=True, color=col)
    txt(sl, title, x + Inches(0.12), Inches(1.88), Inches(2.9), Inches(0.38),
        font="Aptos Display", size=14, bold=True, color=WHITE)
    for j, bullet in enumerate(bullets):
        txt(sl, f"  {bullet}",
            x + Inches(0.12), Inches(2.38 + j * 0.84), Inches(2.85), Inches(0.75),
            font="Aptos", size=11, color=OFFWHITE)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 6 — MODEL ARCHITECTURE
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Model Architecture", 6,
             subtitle="DeBERTa-v3-base — best-in-class encoder for bias classification")
harbinger_footer(sl)

card(sl, Inches(0.4), Inches(1.55), Inches(5.95), Inches(5.6), CARD_BG)
rect(sl, Inches(0.4), Inches(1.55), Inches(5.95), Inches(0.04), CYAN)
txt(sl, "DeBERTa-v3-base Specification",
    Inches(0.55), Inches(1.65), Inches(5.65), Inches(0.42),
    font="Aptos Display", size=17, bold=True, color=WHITE)

specs = [
    ("Architecture",      "Transformer encoder · 12 layers · 183M params"),
    ("Pre-training",      "Replaced Token Detection + ELECTRA-style"),
    ("Key innovation",    "Disentangled attention (separate pos & content)"),
    ("Task head",         "Linear(768 → 15) + BCEWithLogitsLoss"),
    ("Fine-tuning",       "Full fine-tuning — justified by 53k+ examples"),
    ("LLRD",              "Layer-wise LR decay: 2e-7 (embed) → 2e-5 (top)"),
    ("Class imbalance",   "Per-label pos_weight, capped at 20×"),
    ("Precision",         "bfloat16 on Apple Silicon MPS"),
    ("Max seq length",    "512 tokens — handles full HR documents"),
    ("Early stopping",    "Patience = 2 on val macro-F1"),
]
for i, (key, val) in enumerate(specs):
    y = Inches(2.15 + i * 0.46)
    rect(sl, Inches(0.55), y, Inches(1.7), Inches(0.38), BG3)
    txt(sl, key, Inches(0.6), y + Inches(0.04), Inches(1.62), Inches(0.3),
        font="Aptos", size=11, bold=True, color=CYAN)
    txt(sl, val, Inches(2.32), y + Inches(0.04), Inches(3.9), Inches(0.3),
        font="Aptos", size=11, color=OFFWHITE)

card(sl, Inches(6.65), Inches(1.55), Inches(6.28), Inches(5.6), CARD_BG2)
rect(sl, Inches(6.65), Inches(1.55), Inches(6.28), Inches(0.04), ORANGE)
txt(sl, "Why DeBERTa, Not an LLM?",
    Inches(6.8), Inches(1.65), Inches(6.0), Inches(0.42),
    font="Aptos Display", size=17, bold=True, color=WHITE)

reasons = [
    ("Deterministic",  "Same input → same output. LLMs are stochastic — bad for auditing."),
    ("Speed",          "50ms/document vs 1-3s for GPT. Real-time at enterprise scale."),
    ("Cost",           "$0 per document post-training vs ~$0.005 for GPT-4o at scale."),
    ("Privacy",        "Runs fully on-premise. No sensitive HR data sent to third-party APIs."),
    ("Accuracy",       "Domain fine-tuning beats zero-shot GPT. +21.2% macro-F1."),
    ("Control",        "Custom per-label thresholds. Precision/recall tunable for compliance."),
]
for i, (title, desc) in enumerate(reasons):
    y = Inches(2.15 + i * 0.82)
    rect(sl, Inches(6.8), y, Inches(0.07), Inches(0.55), ORANGE)
    txt(sl, title, Inches(6.97), y, Inches(5.8), Inches(0.28),
        font="Aptos", size=13, bold=True, color=CYAN)
    txt(sl, desc, Inches(6.97), y + Inches(0.28), Inches(5.8), Inches(0.42),
        font="Aptos", size=11, color=MUTED)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 7 — TRAINING & PERFORMANCE
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Model Training & Performance", 7,
             subtitle="Epoch-by-epoch results — Epoch 4 is the new best checkpoint")
harbinger_footer(sl)

txt(sl, "Training Progress  (Val Macro-F1 by Epoch)",
    Inches(0.4), Inches(1.55), Inches(7.2), Inches(0.42),
    font="Aptos Display", size=16, bold=True, color=WHITE)

tbl = add_table(sl, Inches(0.4), Inches(2.02), Inches(7.2), Inches(2.85), 6, 4)
for ci, h in enumerate(["Epoch", "Val Macro-F1", "Change", "Status"]):
    style_cell(tbl.cell(0, ci), h, bg=0x0E2841, font_color=WHITE, bold=True, size=13)

rows_data = [
    ("Epoch 1", "0.7488", "Baseline",  "Completed",    0x243E5E),
    ("Epoch 2", "0.7871", "+3.83%",    "Prev. Best ★", 0x1A2E4A),
    ("Epoch 3", "0.7817", "−0.54%",    "Slight dip",   0x243E5E),
    ("Epoch 4", "0.8131", "+3.14%",    "NEW BEST ★★",  0x0D3020),
    ("Epoch 5", "In progress", "—",    "~40 min ETA",  0x243E5E),
]
for ri, (ep, f1, chg, status, bg_int) in enumerate(rows_data):
    r    = ri + 1
    is_best = "BEST" in status
    fc   = GREEN_LT if is_best else WHITE
    style_cell(tbl.cell(r, 0), ep,     bg=bg_int, size=13, font_color=WHITE)
    style_cell(tbl.cell(r, 1), f1,     bg=bg_int, size=13,
               font_color=GREEN_LT if is_best else WHITE, bold=is_best)
    style_cell(tbl.cell(r, 2), chg,    bg=bg_int, size=13, font_color=MUTED if not is_best else WHITE)
    style_cell(tbl.cell(r, 3), status, bg=bg_int, size=13,
               font_color=GREEN_LT if is_best else WHITE, bold=is_best)

# Callout banner
rect(sl, Inches(0.4), Inches(4.98), Inches(7.2), Inches(0.95), BG3)
rect(sl, Inches(0.4), Inches(4.98), Inches(7.2), Inches(0.04), RED)
txt(sl, "After Threshold Tuning:",
    Inches(0.55), Inches(5.04), Inches(7.0), Inches(0.28),
    font="Aptos", size=12, bold=True, color=ORANGE)
txt(sl, "Macro-F1 jumped 0.8131 → 0.8447  (+3.16%)  with zero retraining",
    Inches(0.55), Inches(5.3), Inches(7.0), Inches(0.42),
    font="Aptos Display", size=16, bold=True, color=WHITE)

# Training config — right
card(sl, Inches(7.9), Inches(1.55), Inches(5.05), Inches(5.55), CARD_BG)
rect(sl, Inches(7.9), Inches(1.55), Inches(5.05), Inches(0.04), BLUE)
txt(sl, "Training Configuration",
    Inches(8.05), Inches(1.65), Inches(4.8), Inches(0.42),
    font="Aptos Display", size=16, bold=True, color=WHITE)

cfg = [
    ("Batch size",     "16  (gradient accumulation × 2)"),
    ("Learning rate",  "2e-5  (peak, with LLRD)"),
    ("Epochs planned", "5  (early stop patience = 2)"),
    ("Optimizer",      "AdamW · weight decay 0.01"),
    ("Scheduler",      "Linear warmup 6% → linear decay"),
    ("Hardware",       "Apple Silicon M-series · MPS"),
    ("Time/epoch",     "~50 minutes"),
    ("Loss function",  "BCEWithLogitsLoss + pos_weight"),
]
for i, (k, v) in enumerate(cfg):
    y = Inches(2.15 + i * 0.49)
    txt(sl, f"{k}:", Inches(8.05), y, Inches(1.85), Inches(0.38),
        font="Aptos", size=12, bold=True, color=CYAN)
    txt(sl, v, Inches(9.92), y, Inches(2.85), Inches(0.38),
        font="Aptos", size=12, color=OFFWHITE)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 8 — BENCHMARK vs GPT
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "BiasLens vs GPT-4o-mini — Head-to-Head Benchmark", 8,
             subtitle="200 held-out HR documents · 15 bias labels · Same test set")
harbinger_footer(sl)

kpi_data = [
    ("0.7605", "BiasLens\nMacro F1",   GREEN_LT),
    ("0.6013", "GPT-4o-mini\nMacro F1", RED_LT),
    ("+21.2%",  "BiasLens\nAdvantage",  ORANGE),
    ("10 / 15", "Labels Won\nby BiasLens", CYAN),
    ("63×",     "Speed\nAdvantage",    BLUE),
    ("$0",      "Cost / doc\nBiasLens", GREEN_LT),
]
for i, (val, lbl, col) in enumerate(kpi_data):
    x = Inches(0.35 + i * 2.16)
    kpi_card(sl, x, Inches(1.55), Inches(2.0), Inches(1.3), val, lbl, col)

txt(sl, "Per-Label F1 Score Comparison",
    Inches(0.4), Inches(2.98), Inches(7.8), Inches(0.38),
    font="Aptos Display", size=15, bold=True, color=WHITE)

label_data = [
    ("GENDER",             0.9072, 0.6667, True),
    ("RACIAL",             0.8119, 0.7156, True),
    ("SOCIOECONOMIC",      0.8148, 0.4681, True),
    ("AGE",                0.6897, 0.9091, False),
    ("DISABILITY",         0.9167, 0.9000, True),
    ("STEREOTYPE",         0.7473, 0.2286, True),
    ("NO_BIAS (prec.)",    0.8462, 0.2667, True),
    ("POLITICAL",          0.5926, 0.7000, False),
    ("RELIGIOUS",          0.8085, 0.8095, False),
    ("APPEARANCE",         1.0000, 0.5517, True),
]
tbl2 = add_table(sl, Inches(0.4), Inches(3.42), Inches(7.95), Inches(3.65), 11, 4)
for ci, h in enumerate(["Bias Label", "BiasLens F1", "GPT-4o-mini F1", "Winner"]):
    style_cell(tbl2.cell(0, ci), h, bg=0x0E2841, font_color=WHITE, bold=True, size=12)
for ri, (lbl, df1, gf1, bl_wins) in enumerate(label_data):
    r      = ri + 1
    bg_val = 0x1A3050 if ri % 2 == 0 else 0x243E5E
    winner = "BiasLens ✓" if bl_wins else "GPT ✓"
    wc     = GREEN_LT if bl_wins else RED_LT
    style_cell(tbl2.cell(r, 0), lbl,          bg=bg_val, size=11, align=PP_ALIGN.LEFT, font_color=WHITE)
    style_cell(tbl2.cell(r, 1), f"{df1:.4f}", bg=bg_val, size=11,
               font_color=GREEN_LT if bl_wins else WHITE, bold=bl_wins)
    style_cell(tbl2.cell(r, 2), f"{gf1:.4f}", bg=bg_val, size=11,
               font_color=RED_LT if not bl_wins else WHITE)
    style_cell(tbl2.cell(r, 3), winner,       bg=bg_val, size=11,
               font_color=wc, bold=True)

card(sl, Inches(8.6), Inches(2.98), Inches(4.38), Inches(4.09), CARD_BG2)
rect(sl, Inches(8.6), Inches(2.98), Inches(4.38), Inches(0.04), ORANGE)
txt(sl, "Key Insights",
    Inches(8.75), Inches(3.08), Inches(4.1), Inches(0.38),
    font="Aptos Display", size=15, bold=True, color=ORANGE)

insights = [
    "SOCIOECONOMIC: 0.81 vs 0.47\nGPT misses subtle HR bias completely",
    "STEREOTYPE: 0.75 vs 0.23\nDomain training is decisive here",
    "NO_BIAS: 0.85 vs 0.27\nGPT has massive false positives on clean docs",
    "APPEARANCE: 1.00 vs 0.55\nPerfect detection from training data",
    "GPT leads only on AGE & POLITICAL\n→ priority areas for augmentation",
]
for i, ins in enumerate(insights):
    rect(sl, Inches(8.75), Inches(3.55 + i * 0.65), Inches(0.07), Inches(0.45), ORANGE)
    txt(sl, ins, Inches(8.92), Inches(3.55 + i * 0.65), Inches(3.92), Inches(0.55),
        font="Aptos", size=11, color=MUTED)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 9 — LIVE DEMO RESULTS
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Live Demo Results", 9,
             subtitle="25 purpose-written HR documents tested · all unseen by the model during training")
harbinger_footer(sl)

tbl3 = add_table(sl, Inches(0.4), Inches(1.62), Inches(12.5), Inches(3.25), 6, 4)
for ci, h in enumerate(["Document Type", "Score", "Key Observations", "Highlight Label"]):
    style_cell(tbl3.cell(0, ci), h, bg=0x0E2841, font_color=WHITE, bold=True, size=13)

doc_results = [
    ("Job Descriptions",        "4 / 5", "Gender + Age bias caught with high confidence", "GENDER, AGE"),
    ("Performance Reviews",     "4 / 5", "AGE at 99.9%, GENDER at 97.9%, one FP",        "AGE (99.9%)"),
    ("Interview Feedback",      "3 / 5", "RACIAL partially missed; RELIGIOUS 100%",       "RELIGIOUS (100%)"),
    ("Company Policies",        "3 / 5", "DISABILITY + SEXUAL_ORIENTATION caught",        "DISABILITY"),
    ("Internal Communications", "4 / 5", "Stereotype language detected; 1 FP on clean",   "STEREOTYPE"),
]
for ri, (dtype, score, obs, hl) in enumerate(doc_results):
    r      = ri + 1
    bg_val = 0x1A3050 if ri % 2 == 0 else 0x243E5E
    s_num  = int(score[0])
    s_col  = GREEN_LT if s_num >= 4 else ORANGE
    style_cell(tbl3.cell(r, 0), dtype, bg=bg_val, size=12, align=PP_ALIGN.LEFT, font_color=WHITE)
    style_cell(tbl3.cell(r, 1), score, bg=bg_val, size=13, bold=True, font_color=s_col)
    style_cell(tbl3.cell(r, 2), obs,   bg=bg_val, size=11, align=PP_ALIGN.LEFT, font_color=OFFWHITE)
    style_cell(tbl3.cell(r, 3), hl,    bg=bg_val, size=12, bold=True, font_color=CYAN)

summary_kpis = [
    ("18 / 25", "Correct\nDetections",   GREEN_LT),
    ("72%",     "Overall\nAccuracy",     CYAN),
    ("100%",    "Biased Docs\nFlagged",  ORANGE),
    ("4",       "False Positives\non clean docs", RED_LT),
]
for i, (val, lbl, col) in enumerate(summary_kpis):
    x = Inches(0.4 + i * 3.22)
    kpi_card(sl, x, Inches(5.1), Inches(3.05), Inches(1.52), val, lbl, col)

txt(sl, "Note: False positives on clean documents will be eliminated by threshold tuning after Epoch 5.",
    Inches(0.4), Inches(6.77), Inches(12.5), Inches(0.28),
    font="Aptos", size=11, italic=True, color=MUTED)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 10 — THRESHOLD TUNING
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Threshold Tuning — A Free Performance Boost", 10,
             subtitle="Optimising per-label decision thresholds on the validation set — no retraining needed")
harbinger_footer(sl)

card(sl, Inches(0.4), Inches(1.6), Inches(12.55), Inches(0.82), CARD_BG2)
rect(sl, Inches(0.4), Inches(1.6), Inches(12.55), Inches(0.04), CYAN)
txt(sl,
    "By default the model uses 0.5 for every label.  Threshold tuning sweeps 19 candidates "
    "(0.05 → 0.95) per label and selects the value that maximises F1 on the held-out "
    "validation set — without changing a single model weight.",
    Inches(0.58), Inches(1.68), Inches(12.2), Inches(0.68),
    font="Aptos", size=14, color=OFFWHITE)

rect(sl, Inches(0.4), Inches(2.55), Inches(12.55), Inches(0.75), BG3)
rect(sl, Inches(0.4), Inches(2.55), Inches(12.55), Inches(0.04), RED)
txt(sl, "Result:  Macro-F1 jumped 0.8131 → 0.8447  (+3.16%)  with zero retraining",
    Inches(0.58), Inches(2.66), Inches(12.2), Inches(0.48),
    font="Aptos Display", size=18, bold=True, color=ORANGE)

tbl4 = add_table(sl, Inches(0.4), Inches(3.42), Inches(12.55), Inches(3.0), 6, 5)
for ci, h in enumerate(["Label", "Old Threshold", "New Threshold", "Old F1", "New F1  (+Gain)"]):
    style_cell(tbl4.cell(0, ci), h, bg=0x0E2841, font_color=WHITE, bold=True, size=13)

tuning_rows = [
    ("SOCIOECONOMIC", "0.50", "0.95", "0.8487", "0.9561  (+10.7%)"),
    ("AGE",           "0.50", "0.90", "0.7972", "0.9184  (+12.1%)"),
    ("POLITICAL",     "0.50", "0.95", "0.6584", "0.7942  (+13.6%)"),
    ("STEREOTYPE",    "0.50", "0.85", "0.7377", "0.7812   (+4.4%)"),
    ("DISABILITY",    "0.50", "0.95", "0.7815", "0.8407   (+5.9%)"),
]
for ri, (lbl, ot, nt, of, nf) in enumerate(tuning_rows):
    r      = ri + 1
    bg_val = 0x1A3050 if ri % 2 == 0 else 0x243E5E
    style_cell(tbl4.cell(r, 0), lbl, bg=bg_val, size=12, align=PP_ALIGN.LEFT, bold=True, font_color=WHITE)
    style_cell(tbl4.cell(r, 1), ot,  bg=bg_val, size=12, font_color=MUTED)
    style_cell(tbl4.cell(r, 2), nt,  bg=bg_val, size=12, font_color=CYAN, bold=True)
    style_cell(tbl4.cell(r, 3), of,  bg=bg_val, size=12, font_color=OFFWHITE)
    style_cell(tbl4.cell(r, 4), nf,  bg=bg_val, size=12, font_color=GREEN_LT, bold=True)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 11 — TECHNOLOGY ARCHITECTURE
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Technology Architecture", 11,
             subtitle="End-to-end stack from data ingestion to live public UI")
harbinger_footer(sl)

layers_arch = [
    (CYAN,    "PRESENTATION",  "React 18 + Framer Motion · Vite · Hosted on Vercel",
     "Dark-mode UI · animated scanner · confidence bars · legal references",
     "🌐  biaslens-ui.vercel.app"),
    (BLUE,    "API LAYER",     "FastAPI + Uvicorn · /analyze · /batch · /health",
     "Async model loading · per-label threshold support · CORS enabled",
     "Cloudflare Tunnel → public HTTPS"),
    (ORANGE,  "INFERENCE",     "DeBERTa-v3-base (183M) · PyTorch MPS · bfloat16",
     "BiasPredictor class · batch inference · threshold.json · <100ms latency",
     "outputs/best_model/thresholds.json"),
    (GREEN_LT,"EXPLANATION",   "Llama 3.2 3B via Ollama · Local REST API",
     "4-section output: Biased phrases / Why / Legal risk / Rewrite",
     "Re-enabled after Epoch 5 completes"),
    (RED,     "DATA LAYER",    "53k+ examples · Parquet splits · 15-label binary schema",
     "Train 42,595 / Val 5,324 / Test 5,325 · Stratified split",
     ""),
]

for i, (col, layer, tech, desc, note) in enumerate(layers_arch):
    y = Inches(1.55 + i * 1.05)
    card(sl, Inches(0.35), y, Inches(12.65), Inches(0.95), CARD_BG)
    rect(sl, Inches(0.35), y, Inches(1.5), Inches(0.95), col)
    txt(sl, layer, Inches(0.38), y + Inches(0.08), Inches(1.46), Inches(0.78),
        font="Aptos", size=9, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    txt(sl, tech,  Inches(2.0), y + Inches(0.07), Inches(5.55), Inches(0.34),
        font="Aptos", size=13, bold=True, color=WHITE)
    txt(sl, desc,  Inches(2.0), y + Inches(0.42), Inches(5.55), Inches(0.4),
        font="Aptos", size=11, color=MUTED)
    if note:
        txt(sl, note, Inches(7.65), y + Inches(0.28), Inches(5.2), Inches(0.35),
            font="Aptos", size=12, bold=True, color=CYAN, italic=(i == 3))

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 12 — ROADMAP (Month 2-3 removed)
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)
slide_header(sl, "Roadmap & Next Steps", 12,
             subtitle="What comes after the current training run")
harbinger_footer(sl)

phases = [
    (CYAN,    "This Week",    [
        "✓  Epoch 4 complete — F1 = 0.8131 (new best)",
        "⏳  Epoch 5 in progress (~40 min remaining)",
        "⏳  Re-run threshold tuning on Epoch 5",
        "⏳  Full test set evaluation (5,325 examples)",
        "⏳  Per-label AUC-ROC, precision-recall curves",
    ]),
    (BLUE,    "Next 2 Weeks", [
        "Re-enable Llama 3.2 explanation generation",
        "Augment AGE & POLITICAL labels (GPT leads here)",
        "Add CREDENTIAL_BIAS + GENDERED_LANGUAGE labels",
        "Integrate explanations into the React UI",
        "PDF report export — full audit trail per doc",
    ]),
    (ORANGE,  "Month 1",      [
        "Batch document upload (CSV / PDF / DOCX)",
        "Dashboard — organisation-wide bias heatmap",
        "Role-based access (admin / manager / auditor)",
        "API authentication (JWT) for enterprise deploy",
        "HRMS integration (Workday, SAP HR)",
    ]),
]

COL_W   = Inches(4.15)
COL_GAP = Inches(0.27)
for i, (col, phase, items) in enumerate(phases):
    x = Inches(0.35) + i * (COL_W + COL_GAP)
    card(sl, x, Inches(1.55), COL_W, Inches(5.6), CARD_BG)
    rect(sl, x, Inches(1.55), COL_W, Inches(0.04), col)
    txt(sl, phase, x + Inches(0.15), Inches(1.65), COL_W - Inches(0.3), Inches(0.45),
        font="Aptos Display", size=17, bold=True, color=WHITE)
    for j, item in enumerate(items):
        txt(sl, item,
            x + Inches(0.15), Inches(2.2 + j * 0.88), COL_W - Inches(0.3), Inches(0.8),
            font="Aptos", size=13, color=OFFWHITE)

# ═══════════════════════════════════════════════════════════════════════════════
# SLIDE 13 — CLOSING
# ═══════════════════════════════════════════════════════════════════════════════
sl = blank_slide()
dark_bg(sl)

# Wavy decoration (same as title slide)
pic(sl, WAVY_IMG, Inches(2.24), Inches(0), Inches(3.75), Inches(7.5))

# Harbinger logo
pic(sl, LOGO_IMG, Inches(5.56), Inches(1.2), Inches(2.21), Inches(0.72))

# Main title
txt(sl, "BiasLens",
    Inches(1.5), Inches(2.1), Inches(10.3), Inches(1.0),
    font="Aptos Display", size=60, bold=True,
    color=WHITE, align=PP_ALIGN.CENTER)

# Red underline
hline(sl, Inches(6.16), Inches(3.15), Inches(1.0), RED, thickness_pt=8)

txt(sl, "Making HR Fairer — One Document at a Time.",
    Inches(1.5), Inches(3.3), Inches(10.3), Inches(0.5),
    font="Aptos Display", size=20, italic=True,
    color=MUTED, align=PP_ALIGN.CENTER)

closing_kpis = [
    ("0.8131",  "Macro F1 Score\n(Epoch 4)",      ORANGE),
    ("+21.2%",  "Better than\nGPT-4o-mini",       CYAN),
    ("63×",     "Faster than\nGPT-4o",            WHITE),
    ("$0",      "Cost per doc\nafter training",   GREEN_LT),
    ("15",      "Bias types\ndetected",            BLUE),
]
for i, (val, lbl, col) in enumerate(closing_kpis):
    x = Inches(0.5 + i * 2.55)
    kpi_card(sl, x, Inches(4.05), Inches(2.35), Inches(1.45), val, lbl, col)

txt(sl, "🌐  biaslens-ui.vercel.app",
    Inches(1.5), Inches(5.75), Inches(10.3), Inches(0.45),
    font="Aptos", size=16, bold=True, color=CYAN, align=PP_ALIGN.CENTER)

harbinger_footer(sl)

# ═══════════════════════════════════════════════════════════════════════════════
# SAVE
# ═══════════════════════════════════════════════════════════════════════════════
out = "/Users/Rohit.Singh/Desktop/SLM/BiasLens — AI-Powered HR Bias Detection Platform.pptx"
prs.save(out)
print(f"✅  Saved → {out}")
print(f"   Slides: {len(prs.slides)}")
