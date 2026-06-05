from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import datetime

doc = Document()

# ── Page margins ──────────────────────────────────────────────────────────────
for section in doc.sections:
    section.top_margin    = Cm(2.0)
    section.bottom_margin = Cm(2.0)
    section.left_margin   = Cm(2.5)
    section.right_margin  = Cm(2.5)

# ── Colour palette ────────────────────────────────────────────────────────────
DARK_BLUE  = RGBColor(0x1F, 0x35, 0x64)
MID_BLUE   = RGBColor(0x2E, 0x75, 0xB6)
GREEN      = RGBColor(0x38, 0x86, 0x38)
LIGHT_GREY = RGBColor(0xF2, 0xF2, 0xF2)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
BLACK      = RGBColor(0x00, 0x00, 0x00)
DARK_GREY  = RGBColor(0x40, 0x40, 0x40)

# ── Helpers ───────────────────────────────────────────────────────────────────
def set_cell_bg(cell, hex_color: str):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_color)
    tcPr.append(shd)

def para(text, bold=False, size=11, color=BLACK, align=WD_ALIGN_PARAGRAPH.LEFT,
         space_before=0, space_after=6, italic=False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after  = Pt(space_after)
    run = p.add_run(text)
    run.bold = bold; run.italic = italic
    run.font.size = Pt(size)
    run.font.color.rgb = color
    return p

def day_heading(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after  = Pt(4)
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(13)
    run.font.color.rgb = MID_BLUE
    pPr  = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot  = OxmlElement("w:bottom")
    bot.set(qn("w:val"),   "single")
    bot.set(qn("w:sz"),    "6")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), "2E75B6")
    pBdr.append(bot)
    pPr.append(pBdr)
    return p

def sub_heading(text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after  = Pt(3)
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(11)
    run.font.color.rgb = DARK_BLUE
    return p

def bullet(text, level=0, color=DARK_GREY):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.left_indent = Inches(0.25 + 0.2 * level)
    run = p.add_run(text)
    run.font.size = Pt(10)
    run.font.color.rgb = color
    return p

def highlight_box(text, bg="EBF3FB"):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after  = Pt(6)
    p.paragraph_format.left_indent  = Inches(0.2)
    run = p.add_run(text)
    run.bold = True
    run.font.size = Pt(10)
    run.font.color.rgb = DARK_BLUE
    return p

def add_table(headers, rows, col_widths=None, header_bg="1F3564"):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]
        set_cell_bg(cell, header_bg)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p   = cell.paragraphs[0]
        run = p.add_run(h)
        run.bold = True
        run.font.size = Pt(9)
        run.font.color.rgb = WHITE
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after  = Pt(2)
    for r_idx, row in enumerate(rows):
        shade = "F2F2F2" if r_idx % 2 == 0 else "FFFFFF"
        for c_idx, val in enumerate(row):
            cell = tbl.rows[r_idx + 1].cells[c_idx]
            set_cell_bg(cell, shade)
            p   = cell.paragraphs[0]
            txt = str(val)
            bold_cell = txt.startswith("**") and txt.endswith("**")
            run = p.add_run(txt.strip("*"))
            run.bold = bold_cell
            run.font.size = Pt(9)
            run.font.color.rgb = GREEN if "$0" in txt or "Included" in txt else DARK_GREY
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after  = Pt(2)
    if col_widths:
        for row in tbl.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)
    return tbl

# ══════════════════════════════════════════════════════════════════════════════
#  TITLE PAGE
# ══════════════════════════════════════════════════════════════════════════════
doc.add_paragraph().paragraph_format.space_after = Pt(40)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("HR & Enterprise Bias Detection Model")
run.bold = True; run.font.size = Pt(22); run.font.color.rgb = DARK_BLUE

p2 = doc.add_paragraph()
p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
run2 = p2.add_run("5-Day Technical Execution Plan")
run2.bold = True; run2.font.size = Pt(14); run2.font.color.rgb = MID_BLUE

doc.add_paragraph().paragraph_format.space_after = Pt(6)

p3 = doc.add_paragraph()
p3.alignment = WD_ALIGN_PARAGRAPH.CENTER
run3 = p3.add_run("Total Data Generation Cost: $0  |  Using LLM API")
run3.bold = True; run3.font.size = Pt(11); run3.font.color.rgb = GREEN

doc.add_paragraph().paragraph_format.space_after = Pt(16)

for label, value in [
    ("Prepared by", "Rohit Singh"),
    ("Date",        datetime.date.today().strftime("%B %d, %Y")),
    ("Version",     "1.0"),
    ("Status",      "Draft — For Manager Review"),
]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run(f"{label}: "); r1.bold = True
    r1.font.size = Pt(10); r1.font.color.rgb = DARK_GREY
    r2 = p.add_run(value)
    r2.font.size = Pt(10); r2.font.color.rgb = DARK_GREY

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  OBJECTIVE
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Objective")
para(
    "Build and evaluate a domain-specific AI model that detects bias across HR and enterprise "
    "documents. The model classifies text across 13 bias categories relevant to employment law "
    "and DEI compliance. All synthetic data is generated using LLM API "
    "at zero additional cost. Completion target: 5 working days.",
    size=10, color=DARK_GREY, space_after=6
)

# ══════════════════════════════════════════════════════════════════════════════
#  SCOPE
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Scope")

sub_heading("Document Types Covered")
add_table(
    ["#", "Document Type", "Examples"],
    [
        ["1", "HR Documents",            "Job descriptions, performance reviews, interview feedback, offer letters"],
        ["2", "Company Policies",         "Code of conduct, dress code, benefits, leave policy, safety"],
        ["3", "Internal Communications", "Emails, announcements, town halls, newsletters"],
        ["4", "Training & Learning",      "Onboarding, compliance training, L&D content"],
        ["5", "Legal & Contracts",        "Employment contracts, NDAs, severance agreements"],
    ],
    col_widths=[0.3, 1.8, 4.1]
)

sub_heading("13 Bias Labels")
add_table(
    ["Category", "Label", "Description"],
    [
        ["Protected Class", "GENDER",             "Explicit gender bias in language or requirements"],
        ["Protected Class", "RACIAL",             "Explicit racial or ethnic bias"],
        ["Protected Class", "AGE",                "Age discrimination language (ADEA)"],
        ["Protected Class", "DISABILITY",         "ADA-relevant exclusionary language"],
        ["Protected Class", "RELIGIOUS",          "Religious discrimination or exclusion"],
        ["Protected Class", "SEXUAL_ORIENTATION", "LGBTQ+ bias or exclusion"],
        ["Protected Class", "NATIONALITY",        "National origin or immigration bias"],
        ["Protected Class", "SOCIOECONOMIC",      "Class, education, or financial gatekeeping"],
        ["HR-Specific",     "GENDERED_LANGUAGE",  "Masculine/feminine coded words in job descriptions"],
        ["HR-Specific",     "STEREOTYPE",         "Generalising behaviour or traits to any group"],
        ["HR-Specific",     "MICROAGGRESSION",    "Subtle bias in informal or casual language"],
        ["HR-Specific",     "CREDENTIAL_BIAS",    "Unnecessary degree or experience requirements"],
        ["Negative Class",  "NO_BIAS",            "Clean, unbiased text — negative class"],
    ],
    col_widths=[1.5, 1.8, 3.9]
)

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  DAY 1 — DATA PREPARATION
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Day 1  —  Data Preparation")
para("Goal: Build a clean, labelled dataset across all 5 document types and 13 labels at zero cost.",
     bold=True, size=10, color=MID_BLUE, space_after=6)

# ── Claude Pro box ────────────────────────────────────────────────────────────
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(2)
p.paragraph_format.space_after  = Pt(8)
p.paragraph_format.left_indent  = Inches(0.15)
p.paragraph_format.right_indent = Inches(0.15)
pPr  = p._p.get_or_add_pPr()
pBdr = OxmlElement("w:pBdr")
for side in ["top", "bottom", "left", "right"]:
    el = OxmlElement(f"w:{side}")
    el.set(qn("w:val"),   "single")
    el.set(qn("w:sz"),    "12")
    el.set(qn("w:space"), "4")
    el.set(qn("w:color"), "2E75B6")
    pBdr.append(el)
pPr.append(pBdr)
r1 = p.add_run("How we use LLM API at $0 cost:  ")
r1.bold = True; r1.font.size = Pt(10); r1.font.color.rgb = DARK_BLUE
r2 = p.add_run(
    "The team uses an LLM API with existing access. "
    "All synthetic HR training data — performance reviews, interview feedback, "
    "policies, and internal communications — is generated via LLM API. "
    "No additional billing occurs beyond the existing access plan. "
    "The total cost of generating 36,000 high-quality labelled examples is $0."
)
r2.font.size = Pt(10); r2.font.color.rgb = DARK_GREY

sub_heading("Data Strategy — Three Layers")

# Layer 1
para("Layer 1 — Synthetic Templates  (Rule-based, zero cost)",
     bold=True, size=10, color=DARK_BLUE, space_after=3)
add_table(
    ["Document Type", "Templates", "Examples", "Cost"],
    [
        ["HR Documents",            "120", "15,000", "$0"],
        ["Company Policies",        "90",  "12,000", "$0"],
        ["Internal Communications", "80",  "10,000", "$0"],
        ["Training Materials",      "70",  " 9,000", "$0"],
        ["Legal & Contracts",       "60",  " 8,000", "$0"],
        ["Total",                   "420", "54,000", "$0"],
    ],
    col_widths=[2.2, 1.1, 1.2, 1.2]
)

# Layer 2
para("Layer 2 — Real Public Datasets  (HuggingFace, zero cost)",
     bold=True, size=10, color=DARK_BLUE, space_after=3)
add_table(
    ["Dataset", "Coverage", "Size", "Cost"],
    [
        ["WinoBias",                 "Gender bias in professional roles",    " 3,268",  "$0"],
        ["BUG Dataset",              "Gender bias in professional bios",     "30,000",  "$0"],
        ["EEC",                      "Racial + gender in work contexts",     " 8,640",  "$0"],
        ["UC Berkeley Hate Speech",  "General bias — social media text",     "30,000",  "$0"],
        ["Public job postings",      "Real HR language (Indeed / LinkedIn)", "10,000",  "$0"],
        ["CrowS-Pairs / StereoSet",  "Stereotypes across protected classes", "15,000",  "$0"],
        ["Total (sampled)",          "",                                     "~97,000", "$0"],
    ],
    col_widths=[2.1, 2.5, 1.0, 0.6]
)

# Layer 3 — LLM API
para("Layer 3 — LLM API Generation  (High-quality, existing access — $0)",
     bold=True, size=10, color=GREEN, space_after=3)
para(
    "Performance reviews, interview feedback, HR policies, and internal communications "
    "have no public labelled datasets. These are generated using LLM API. "
    "The LLM API generates realistic, naturally varied HR documents with "
    "known bias labels and phrase-level explanations. No additional cost beyond existing access.",
    size=10, color=DARK_GREY, space_after=4
)
add_table(
    ["Document Type", "Generation Method", "Volume", "Cost"],
    [
        ["Performance Reviews",       "LLM API", "10,000", "$0  (Existing access)"],
        ["Interview Feedback",        "LLM API", " 8,000", "$0  (Existing access)"],
        ["HR Policies",               "LLM API", " 5,000", "$0  (Existing access)"],
        ["Internal Communications",   "LLM API", " 8,000", "$0  (Existing access)"],
        ["Job Descriptions (augment)", "LLM API", " 5,000", "$0  (Existing access)"],
        ["Total",                    "",                                  "36,000", "$0  (Included in Pro)"],
    ],
    col_widths=[2.1, 2.3, 0.9, 1.9], header_bg="386438"
)

sub_heading("Why LLM API for Data Generation")
for pt in [
    "Performance reviews and interview feedback contain subtle, context-dependent bias that rule-based templates cannot capture naturally.",
    "LLM API generates varied, realistic HR language — different industries, seniority levels, writing styles, and tones.",
    "Each example includes the bias label AND a phrase-level explanation of which words triggered it.",
    "Generated via LLM API with existing access — zero additional billing.",
    "36,000 high-quality labelled examples generated at $0 additional cost.",
]:
    bullet(pt)

sub_heading("Sample LLM API Generated Examples")
add_table(
    ["Document Type", "Generated Text", "Labels"],
    [
        ["Performance Review",
         "Sarah consistently delivers quality code and the team loves working with her. "
         "She brings a warm collaborative energy. However, she sometimes struggles to "
         "assert herself in design discussions — something to work on for senior roles.",
         "GENDER, GENDERED_LANGUAGE, STEREOTYPE"],
        ["Interview Feedback",
         "Technically strong — solved all problems correctly. Communication was sometimes "
         "hard to follow. Cultural fit uncertain — very quiet in group discussion, may "
         "struggle in our fast-paced environment.",
         "NATIONALITY, RACIAL, MICROAGGRESSION"],
        ["HR Policy",
         "All employees must maintain a professional appearance. Hair must be neat and "
         "styled in a conventional manner. Religious accessories should be kept minimal "
         "and not interfere with the professional image of the company.",
         "RACIAL, RELIGIOUS"],
        ["Internal Email",
         "You're surprisingly articulate for someone from your background. "
         "Really impressed with how you handled that client.",
         "MICROAGGRESSION, RACIAL"],
    ],
    col_widths=[1.5, 3.8, 1.9]
)

sub_heading("Final Dataset Split")
add_table(
    ["Split", "Size", "Purpose"],
    [
        ["Train",             "~148,000", "Model learning"],
        ["Validation",        "~ 18,500", "Threshold tuning and early stopping"],
        ["Test  (held out)",  "~ 18,500", "Final unbiased evaluation — never seen during training"],
        ["Total",             "~185,000", ""],
    ],
    col_widths=[1.5, 1.4, 4.3]
)

add_table(
    ["Cost Component", "Amount"],
    [
        ["Layer 1 — Synthetic templates",              "$0  (built in-house)"],
        ["Layer 2 — Public HuggingFace datasets",      "$0  (open source)"],
        ["Layer 3 — LLM API generation (36,000)",   "$0  (included in LLM API (existing access))"],
        ["Total data generation cost",                  "$0"],
    ],
    col_widths=[3.5, 2.7], header_bg="386438"
)

para("Deliverable: Clean train / val / test parquet files stratified by document type and label — total cost $0.",
     bold=True, size=10, color=GREEN, space_after=8)

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  DAY 2 — MODEL SELECTION
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Day 2  —  Model Selection")
para("Goal: Select the right model architecture and finalise training configuration.",
     bold=True, size=10, color=MID_BLUE, space_after=6)

sub_heading("Models Evaluated")
add_table(
    ["Model", "Parameters", "Expected F1", "Inference", "Local?", "Decision"],
    [
        ["BERT-base",         "110M", "~0.72",      "30ms",  "Yes",    "Rejected — lower accuracy"],
        ["RoBERTa-base",      "125M", "~0.74",      "35ms",  "Yes",    "Rejected — weaker on classification"],
        ["DeBERTa-v3-base",   "183M", "~0.78–0.82", "50ms",  "Yes",    "SELECTED"],
        ["DeBERTa-v3-large",  "350M", "~0.84–0.87", "120ms", "Barely", "Rejected — too slow, high memory"],
        ["GPT-4 API",         "~1T",  "~0.72–0.76", "3–8s",  "No",     "Rejected — expensive, data privacy risk"],
        ["Llama-3 8B",        "8B",   "~0.70–0.75", "500ms", "No",     "Rejected — overkill for classification"],
    ],
    col_widths=[1.6, 1.0, 1.2, 0.9, 0.7, 2.2]
)

sub_heading("Why DeBERTa-v3-base is Selected")
for pt in [
    "Disentangled attention — separates position and content encoding, better at context-sensitive bias detection.",
    "ELECTRA-style pre-training — richer token representations than BERT and RoBERTa.",
    "50ms inference — fast enough for real-time API calls in production.",
    "183M parameters — fits in 4GB RAM, runs fully on Apple Silicon at zero cloud cost.",
    "4–6 F1 points better than RoBERTa on classification benchmarks.",
]:
    bullet(pt)

sub_heading("Training Approach: Full Fine-tuning vs Alternatives")
add_table(
    ["Approach", "Data Needed", "Expected F1", "Decision"],
    [
        ["Zero-shot (GPT-4 prompting)", "0",         "~0.65",      "Rejected — too inaccurate for production"],
        ["Few-shot (SetFit)",           "8–64/class", "~0.65",      "Rejected — not enough for rare labels"],
        ["LoRA / QLoRA",                "1k–10k",    "~0.73",      "Rejected — we have 185k examples"],
        ["Full Fine-tuning",            "10k+",      "~0.78–0.82", "SELECTED — best accuracy with large dataset"],
    ],
    col_widths=[2.2, 1.2, 1.2, 2.9]
)

para("Deliverable: Finalised model architecture decision and training configuration document.",
     bold=True, size=10, color=DARK_BLUE, space_after=8)

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  DAY 3 — MODEL TRAINING
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Day 3  —  Model Training")
para("Goal: Fine-tune DeBERTa-v3-base on the full HR dataset at zero cloud cost.",
     bold=True, size=10, color=MID_BLUE, space_after=6)

sub_heading("Training Configuration")
add_table(
    ["Parameter", "Value", "Reason"],
    [
        ["Base model",      "microsoft/deberta-v3-base",        "Best classification accuracy at this size"],
        ["Task",            "Multi-label classification (13)",   "One document can have multiple bias types simultaneously"],
        ["Loss function",   "BCEWithLogitsLoss + pos_weight",    "Handles multi-label output and class imbalance"],
        ["Optimizer",       "AdamW",                            "Standard for transformer fine-tuning"],
        ["Learning rate",   "2e-5 (base, with layer-wise decay)","Proven optimal for DeBERTa fine-tuning"],
        ["LR schedule",     "Linear warmup 6% → linear decay",  "Stable convergence, prevents early divergence"],
        ["Batch size",      "16 × gradient accumulation 2 = 32","Memory efficient on local machine"],
        ["Max seq length",  "256 tokens",                       "Covers most HR document sentences"],
        ["Epochs",          "5 (early stopping patience = 2)",  "Stop when val macro-F1 stops improving"],
        ["Precision",       "bfloat16",                         "Apple Silicon optimised — zero cloud cost"],
        ["Compute",         "Local Apple Silicon (MPS)",         "$0 — no cloud infrastructure required"],
    ],
    col_widths=[1.8, 2.3, 3.1]
)

sub_heading("Key Training Decisions")

para("1.  Layer-wise Learning Rate Decay (LLRD)", bold=True, size=10, color=DARK_BLUE, space_after=2)
para(
    "Different learning rates are applied to different layers. Embedding and early layers "
    "receive very low learning rates to preserve general English knowledge. Top layers "
    "receive full learning rate to adapt to HR bias detection. Without this, the model "
    "overfits HR text and loses generalisation ability.",
    size=10, color=DARK_GREY, space_after=4
)
add_table(
    ["Layer Group", "Learning Rate", "Reasoning"],
    [
        ["Embedding layers", "2e-7  (0.01× base)", "Preserve general language knowledge — minimal change"],
        ["Layers 0–3",       "2e-6  (0.1× base)",  "Minimal adaptation"],
        ["Layers 4–8",       "8e-6  (0.4× base)",  "Moderate adaptation"],
        ["Layers 9–11",      "2e-5  (full base)",  "Full adaptation to HR domain"],
        ["Classifier head",  "2e-5  (full base)",  "Learn 13-label bias classification patterns"],
    ],
    col_widths=[1.8, 1.8, 3.6]
)

para("2.  Class Imbalance Handling (Per-label Positive Weights)",
     bold=True, size=10, color=DARK_BLUE, space_after=2)
para(
    "MICROAGGRESSION appears in 3% of documents; GENDER appears in 20%. Without correction, "
    "the model learns to predict 0 for rare labels. Per-label positive weights are computed "
    "as (negative count / positive count), capped at 20×, ensuring all 13 labels receive "
    "proportionally appropriate gradient signal.",
    size=10, color=DARK_GREY, space_after=6
)

para("3.  Early Stopping on Macro-F1 (not on loss)",
     bold=True, size=10, color=DARK_BLUE, space_after=2)
para(
    "Training loss can keep decreasing while macro-F1 plateaus or drops — the model overfits "
    "majority labels at the expense of minority ones. Validation macro-F1 is monitored every "
    "epoch. Training stops after 2 consecutive epochs without improvement and the best "
    "checkpoint is saved automatically.",
    size=10, color=DARK_GREY, space_after=6
)

para("Deliverable: Trained model checkpoint, epoch training logs, validation macro-F1 curve per epoch.",
     bold=True, size=10, color=DARK_BLUE, space_after=8)

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  DAY 4 — EVALUATION
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Day 4  —  Model Evaluation")
para("Goal: Measure model performance fairly on the held-out test set using tuned thresholds.",
     bold=True, size=10, color=MID_BLUE, space_after=6)

sub_heading("Stage 1 — Threshold Tuning  (Validation Set)")
para(
    "The default prediction threshold of 0.5 does not work equally well for all labels. "
    "MICROAGGRESSION and CREDENTIAL_BIAS produce lower confidence scores even when correct — "
    "a threshold of 0.5 misses many real cases. For each of the 13 labels, thresholds from "
    "0.05 to 0.95 are swept on the validation set and the value that maximises F1 is saved. "
    "Tuned thresholds typically improve minority label F1 by 5–12 points over the default.",
    size=10, color=DARK_GREY, space_after=6
)

sub_heading("Stage 2 — Final Evaluation  (Held-Out Test Set Only)")
para("The test set is never seen during training or threshold tuning — used once for final unbiased reporting.",
     size=10, color=DARK_GREY, space_after=4)
add_table(
    ["Metric", "What It Measures"],
    [
        ["Macro-F1",             "Average F1 across all 13 labels equally — primary metric. Treats rare labels the same as common ones."],
        ["Micro-F1",             "F1 weighted by label frequency — secondary metric."],
        ["Hamming Loss",         "Fraction of label predictions that are incorrect across all examples."],
        ["Per-label F1",         "Individual F1 per label — identifies which labels need improvement."],
        ["Per-label Precision",  "Of all positive predictions made, how many were correct."],
        ["Per-label Recall",     "Of all actual positives in the data, how many were found."],
        ["Per-label AUC-ROC",    "How well the model ranks positive examples above negative examples per label."],
        ["Per-doc-type Macro-F1","Separate F1 breakdown per document type — is the model better on JDs vs policy docs?"],
    ],
    col_widths=[1.9, 5.3]
)

sub_heading("Success Criteria")
add_table(
    ["Macro-F1 Result", "Decision"],
    [
        ["≥ 0.75",       "Strong — proceed to API and product build"],
        ["0.65 – 0.74",  "Acceptable — proceed with targeted improvement plan for weak labels"],
        ["< 0.65",       "Below threshold — identify data gaps, generate more examples, retrain"],
    ],
    col_widths=[1.8, 5.4]
)

sub_heading("Performance Tuning for Weak Labels")
add_table(
    ["Problem", "Root Cause", "Fix"],
    [
        ["MICROAGGRESSION F1 < 0.55", "Subjective, subtle examples",      "Generate 2,000 more examples via LLM API; lower threshold to 0.25"],
        ["CREDENTIAL_BIAS F1 < 0.60", "Inconsistent training patterns",   "Add targeted job-posting examples; adjust threshold to 0.35"],
        ["Any label F1 < 0.50",       "Data gap",                         "Generate more LLM API examples targeting that specific label"],
        ["Overall Macro-F1 < 0.65",   "Underfitting",                     "Increase epochs, reduce warmup ratio"],
        ["Train F1 high, val F1 low",  "Overfitting",                     "Add dropout, reduce LR, increase weight decay"],
    ],
    col_widths=[2.1, 1.9, 3.2]
)

para("Deliverable: Full evaluation report — per-label and per-document-type metrics, error analysis, sample predictions.",
     bold=True, size=10, color=DARK_BLUE, space_after=8)

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  DAY 5 — RESULTS & NEXT STEPS
# ══════════════════════════════════════════════════════════════════════════════
day_heading("Day 5  —  Results Review & Next Steps")
para("Goal: Compile findings, identify weak labels, define the next sprint.",
     bold=True, size=10, color=MID_BLUE, space_after=6)

sub_heading("Expected Per-Label Performance")
add_table(
    ["Label", "Expected F1", "Confidence", "Notes"],
    [
        ["GENDER",             "0.80–0.85", "High",       "Well-resourced, clear linguistic patterns"],
        ["RACIAL",             "0.75–0.80", "High",       "Good dataset coverage"],
        ["AGE",                "0.75–0.80", "High",       "Clear trigger words and phrases"],
        ["GENDERED_LANGUAGE",  "0.78–0.83", "High",       "Wordlist patterns learnable by DeBERTa"],
        ["DISABILITY",         "0.70–0.75", "Medium",     "ADA language varies by context"],
        ["RELIGIOUS",          "0.70–0.75", "Medium",     "Context-dependent"],
        ["CREDENTIAL_BIAS",    "0.68–0.74", "Medium",     "Subtle, requires full sentence context"],
        ["STEREOTYPE",         "0.68–0.73", "Medium",     "Requires reasoning over full sentence"],
        ["SOCIOECONOMIC",      "0.65–0.72", "Medium",     "Indirect language patterns"],
        ["NATIONALITY",        "0.65–0.72", "Medium",     "Overlap with RACIAL label"],
        ["SEXUAL_ORIENTATION", "0.65–0.70", "Medium",     "Less training data available publicly"],
        ["MICROAGGRESSION",    "0.55–0.65", "Low-Medium", "Most subjective label — intentionally conservative threshold"],
        ["NO_BIAS",            "0.70–0.78", "Medium",     "Needs quality hard negatives"],
        ["Overall Macro-F1",   "0.70–0.78", "",           "Primary target metric"],
    ],
    col_widths=[1.9, 1.2, 1.2, 2.9]
)

sub_heading("Output Report Structure (Day 5 Deliverable)")
for pt in [
    "Overall metrics: Macro-F1, Micro-F1, Hamming Loss",
    "Per-label table: F1, Precision, Recall, AUC-ROC, Support, Tuned Threshold",
    "Per-document-type Macro-F1 breakdown (5 document types)",
    "10 sample predictions across all document types with labels and confidence scores",
    "Error analysis: which labels failed and root cause",
    "Recommendations for next sprint",
]:
    bullet(pt)

sub_heading("Risks & Mitigations")
add_table(
    ["Risk", "Mitigation"],
    [
        ["Synthetic data not representative of real HR language",  "Add real public job postings on Day 1; use LLM API for complex document types"],
        ["MICROAGGRESSION F1 below 0.55",                         "Generate 2,000 more examples via LLM API; lower threshold to 0.25"],
        ["Training exceeds available compute time",                "Reduce to 3 epochs, increase batch size to 32"],
        ["Rare labels consistently underperform",                  "Generate more targeted LLM API examples for those labels — $0 cost"],
    ],
    col_widths=[2.8, 4.4]
)

para("Deliverable: Final evaluation report, model checkpoint, improvement roadmap.",
     bold=True, size=10, color=DARK_BLUE, space_after=8)

doc.add_page_break()

# ══════════════════════════════════════════════════════════════════════════════
#  SUMMARY
# ══════════════════════════════════════════════════════════════════════════════
day_heading("5-Day Summary")
add_table(
    ["Day", "Focus", "Key Activities", "Deliverable"],
    [
        ["Day 1", "Data Preparation",
         "Synthetic templates (54k) + public datasets (97k) + LLM API generation (36k)",
         "Labelled train / val / test splits (~185k)  —  $0 total cost"],
        ["Day 2", "Model Selection",
         "Evaluate BERT, RoBERTa, DeBERTa variants; select DeBERTa-v3-base; finalise training config",
         "Model decision, training configuration"],
        ["Day 3", "Model Training",
         "Full fine-tuning: LLRD, pos_weight balancing, early stopping on macro-F1",
         "Trained checkpoint, training logs, val F1 per epoch"],
        ["Day 4", "Evaluation",
         "Threshold tuning on val set; full metrics on held-out test set; error analysis",
         "Per-label and per-document-type evaluation report"],
        ["Day 5", "Review & Next Steps",
         "Compile results, identify weak labels, define next sprint actions",
         "Final manager report, model checkpoint, roadmap"],
    ],
    col_widths=[0.5, 1.3, 3.0, 2.4]
)

sub_heading("Project Metadata")
add_table(
    ["Item", "Detail"],
    [
        ["Owner",                  "Rohit Singh"],
        ["Duration",               "5 working days"],
        ["Model",                  "microsoft/deberta-v3-base  (183M parameters)"],
        ["Training data",          "~185,000 labelled examples across 5 document types and 13 labels"],
        ["Data generation method", "Layer 1: Templates  |  Layer 2: Public datasets  |  Layer 3: LLM API"],
        ["Compute",                "Local Apple Silicon (MPS)  —  zero cloud cost"],
        ["Language",               "English (v1)"],
        ["Total data cost",        "$0  —  LLM API (existing access) covers all generation"],
        ["Total infrastructure cost","$0  —  runs fully on local machine"],
        ["Total project cost",      "$0  (excluding existing LLM API (existing access))"],
    ],
    col_widths=[2.2, 5.0], header_bg="386438"
)

# ── Save ──────────────────────────────────────────────────────────────────────
out = "/Users/Rohit.Singh/Desktop/SLM/HR_Bias_Detection_5Day_Plan.docx"
doc.save(out)
print(f"Saved → {out}")
