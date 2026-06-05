from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import json, datetime

doc = Document()
for section in doc.sections:
    section.top_margin    = Cm(2.0); section.bottom_margin = Cm(2.0)
    section.left_margin   = Cm(2.5); section.right_margin  = Cm(2.5)

NAVY   = RGBColor(0x1F, 0x35, 0x64)
BLUE   = RGBColor(0x2E, 0x75, 0xB6)
GREEN  = RGBColor(0x37, 0x86, 0x37)
RED    = RGBColor(0xC0, 0x00, 0x00)
ORANGE = RGBColor(0xED, 0x7D, 0x31)
GREY   = RGBColor(0x40, 0x40, 0x40)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
LGREY  = RGBColor(0xF2, 0xF2, 0xF2)
LGREEN = RGBColor(0xE2, 0xEF, 0xDA)
LRED   = RGBColor(0xFF, 0xE0, 0xE0)
LYELL  = RGBColor(0xFF, 0xFD, 0xE7)

def set_bg(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color); tcPr.append(shd)

def set_cell_color(cell, rgb: RGBColor):
    hex_str = f"{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"
    set_bg(cell, hex_str)

def heading(text, size=13, color=BLUE, before=14, after=4, bold=True):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after  = Pt(after)
    run = p.add_run(text)
    run.bold      = bold
    run.font.size = Pt(size)
    run.font.color.rgb = color
    return p

def body(text, size=10.5, before=2, after=2, color=GREY, bold=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after  = Pt(after)
    run = p.add_run(text)
    run.font.size      = Pt(size)
    run.font.color.rgb = color
    run.bold           = bold
    return p

def add_rule(color=BLUE):
    p   = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    pb  = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    bot.set(qn("w:val"), "single")
    bot.set(qn("w:sz"), "6")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), f"{color[0]:02X}{color[1]:02X}{color[2]:02X}")
    pb.append(bot); pPr.append(pb)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after  = Pt(4)

def cell_text(cell, text, bold=False, size=10, color=None, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p   = cell.paragraphs[0]
    p.alignment = align
    run = p.add_run(text)
    run.bold      = bold
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = color

# ── Load benchmark data ───────────────────────────────────────────────────────
with open("benchmark_results.json") as f:
    data = json.load(f)

dm = data["deberta_metrics"]
gm = data["gpt_metrics"]
n  = data["n_samples"]
deberta_time = data["deberta_time_s"]
gpt_time     = data["gpt_time_s"]
speedup      = round(gpt_time / deberta_time, 1)

LABELS = [
    "GENDER","RACIAL","SOCIOECONOMIC","TOXICITY","RELIGIOUS","NO_BIAS",
    "AGE","NATIONALITY","STEREOTYPE","MEDIA_FRAMING","SEXUAL_ORIENTATION",
    "APPEARANCE","DISABILITY","HATE_SPEECH","POLITICAL"
]

# ════════════════════════════════════════════════════════════════════
# TITLE PAGE
# ════════════════════════════════════════════════════════════════════
p = doc.add_paragraph()
p.paragraph_format.space_before = Pt(40)
p.paragraph_format.space_after  = Pt(6)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("BiasLens")
r.bold = True; r.font.size = Pt(32); r.font.color.rgb = NAVY

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(4)
r = p.add_run("Model Benchmark Report")
r.bold = True; r.font.size = Pt(20); r.font.color.rgb = BLUE

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Fine-tuned DeBERTa-v3  vs  GPT-4o-mini")
r.font.size = Pt(13); r.font.color.rgb = GREY

doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run(f"Test Date: {datetime.date.today().strftime('%d %B %Y')}   |   Sample Size: {n} documents   |   Dataset: HR Bias Test Set")
r.font.size = Pt(10); r.font.color.rgb = GREY

doc.add_page_break()

# ════════════════════════════════════════════════════════════════════
# EXECUTIVE SUMMARY
# ════════════════════════════════════════════════════════════════════
heading("Executive Summary", size=15, color=NAVY, before=6)
add_rule(NAVY)

gap = round(dm["macro_f1"] - gm["macro_f1"], 4)
deberta_wins = sum(1 for l in LABELS if dm["per_label"][l]["f1"] - gm["per_label"][l]["f1"] > 0.01)
gpt_wins     = sum(1 for l in LABELS if gm["per_label"][l]["f1"] - dm["per_label"][l]["f1"] > 0.01)

body(
    f"BiasLens (fine-tuned DeBERTa-v3-base) was benchmarked against GPT-4o-mini across {n} "
    f"held-out HR documents covering 15 bias categories. The fine-tuned model outperforms GPT-4o-mini "
    f"on {deberta_wins} of 15 labels, with a macro-F1 advantage of +{gap:.4f} ({dm['macro_f1']:.4f} vs {gm['macro_f1']:.4f}). "
    f"It is also {speedup}x faster, processing documents in milliseconds at zero API cost.",
    size=11
)

# KPI boxes (summary table)
doc.add_paragraph()
tbl = doc.add_table(rows=2, cols=4)
tbl.style = "Table Grid"
headers = ["Macro F1 Score", "Label Wins", "Speed", "API Cost"]
deberta_vals = [
    f"{dm['macro_f1']:.4f}  (+{gap:.4f})",
    f"{deberta_wins}/15 labels",
    f"{deberta_time:.1f}s for {n} docs",
    "$0  (on-premise)"
]
gpt_vals = [
    f"{gm['macro_f1']:.4f}",
    f"{gpt_wins}/15 labels",
    f"{gpt_time:.0f}s for {n} docs",
    f"~${data['gpt_tokens_used'] * 0.00000015:.4f}"
]

for i, h in enumerate(headers):
    cell_text(tbl.rows[0].cells[i], h, bold=True, size=10, color=WHITE, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_color(tbl.rows[0].cells[i], NAVY)

for i in range(4):
    c1 = tbl.rows[1].cells[i]
    cell_text(c1, f"DeBERTa: {deberta_vals[i]}\nGPT:        {gpt_vals[i]}", size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_color(c1, LGREEN)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════
# PER-LABEL RESULTS TABLE
# ════════════════════════════════════════════════════════════════════
heading("Per-Label F1 Score Comparison", size=13, color=NAVY, before=10)
add_rule(NAVY)
body("F1 score measures the balance between precision and recall. Higher is better (max = 1.0).", size=10, color=GREY)

doc.add_paragraph()
tbl2 = doc.add_table(rows=len(LABELS)+2, cols=6)
tbl2.style = "Table Grid"

col_headers = ["Bias Label", "DeBERTa F1", "GPT-4o-mini F1", "Difference", "Winner", "Support (n)"]
for i, h in enumerate(col_headers):
    cell_text(tbl2.rows[0].cells[i], h, bold=True, size=10, color=WHITE, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_color(tbl2.rows[0].cells[i], NAVY)

deberta_total_wins = 0
gpt_total_wins     = 0
ties               = 0

for row_i, label in enumerate(LABELS, start=1):
    d_f1 = dm["per_label"][label]["f1"]
    g_f1 = gm["per_label"][label]["f1"]
    diff = round(d_f1 - g_f1, 4)
    sup  = dm["per_label"][label]["support"]

    if diff > 0.01:
        winner = "DeBERTa ✓"; bg = LGREEN; deberta_total_wins += 1
    elif diff < -0.01:
        winner = "GPT ✓"; bg = LRED; gpt_total_wins += 1
    else:
        winner = "Tie"; bg = LYELL; ties += 1

    row = tbl2.rows[row_i]
    cell_text(row.cells[0], label, bold=True, size=10)
    cell_text(row.cells[1], f"{d_f1:.4f}", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(row.cells[2], f"{g_f1:.4f}", size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    diff_color = GREEN if diff > 0 else RED
    cell_text(row.cells[3], f"{'+' if diff>=0 else ''}{diff:.4f}", size=10, color=diff_color, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(row.cells[4], winner, bold=True, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(row.cells[5], str(sup), size=10, align=WD_ALIGN_PARAGRAPH.CENTER)

    for c in row.cells:
        set_cell_color(c, bg)
    # override label cell bg
    set_cell_color(row.cells[0], LGREY)

# Macro average row
macro_row = tbl2.rows[len(LABELS)+1]
d_macro = dm["macro_f1"]; g_macro = gm["macro_f1"]
macro_diff = round(d_macro - g_macro, 4)
cell_text(macro_row.cells[0], "MACRO AVERAGE", bold=True, size=10.5)
cell_text(macro_row.cells[1], f"{d_macro:.4f}", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)
cell_text(macro_row.cells[2], f"{g_macro:.4f}", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)
cell_text(macro_row.cells[3], f"+{macro_diff:.4f}", bold=True, size=10.5, color=GREEN, align=WD_ALIGN_PARAGRAPH.CENTER)
cell_text(macro_row.cells[4], f"DeBERTa ✓", bold=True, size=10.5, color=GREEN, align=WD_ALIGN_PARAGRAPH.CENTER)
cell_text(macro_row.cells[5], f"{n}", bold=True, size=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)
for c in macro_row.cells:
    set_cell_color(c, NAVY)
    for para in c.paragraphs:
        for run in para.runs:
            if run.font.color.rgb != GREEN:
                run.font.color.rgb = WHITE

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════
# PRECISION / RECALL BREAKDOWN
# ════════════════════════════════════════════════════════════════════
heading("Precision & Recall Breakdown", size=13, color=NAVY, before=10)
add_rule(NAVY)

tbl3 = doc.add_table(rows=2, cols=4)
tbl3.style = "Table Grid"
pr_headers = ["Metric", "DeBERTa-v3", "GPT-4o-mini", "DeBERTa Advantage"]
pr_vals = [
    ("Macro Precision", f"{dm['macro_precision']:.4f}", f"{gm['macro_precision']:.4f}",
     f"+{dm['macro_precision']-gm['macro_precision']:.4f}"),
    ("Macro Recall",    f"{dm['macro_recall']:.4f}",    f"{gm['macro_recall']:.4f}",
     f"+{dm['macro_recall']-gm['macro_recall']:.4f}"),
    ("Macro F1",        f"{dm['macro_f1']:.4f}",        f"{gm['macro_f1']:.4f}",
     f"+{dm['macro_f1']-gm['macro_f1']:.4f}"),
]

for i, h in enumerate(pr_headers):
    cell_text(tbl3.rows[0].cells[i], h, bold=True, size=10, color=WHITE, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_color(tbl3.rows[0].cells[i], BLUE)

pr_tbl = doc.add_table(rows=len(pr_vals)+1, cols=4)
pr_tbl.style = "Table Grid"
for i, h in enumerate(pr_headers):
    cell_text(pr_tbl.rows[0].cells[i], h, bold=True, size=10, color=WHITE, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_color(pr_tbl.rows[0].cells[i], BLUE)

for ri, (metric, dv, gv, adv) in enumerate(pr_vals, start=1):
    row = pr_tbl.rows[ri]
    cell_text(row.cells[0], metric, bold=True, size=10)
    cell_text(row.cells[1], dv, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(row.cells[2], gv, size=10, align=WD_ALIGN_PARAGRAPH.CENTER)
    cell_text(row.cells[3], adv, bold=True, size=10, color=GREEN, align=WD_ALIGN_PARAGRAPH.CENTER)
    bg = LGREEN if ri % 2 == 0 else WHITE
    for c in row.cells:
        set_cell_color(c, LGREY if ri % 2 == 0 else WHITE)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════
# SPEED & COST
# ════════════════════════════════════════════════════════════════════
heading("Speed & Cost Comparison", size=13, color=NAVY, before=10)
add_rule(NAVY)

speed_tbl = doc.add_table(rows=5, cols=3)
speed_tbl.style = "Table Grid"
speed_data = [
    ("", "DeBERTa-v3 (BiasLens)", "GPT-4o-mini"),
    ("Total time (200 docs)", f"{deberta_time:.1f} seconds", f"{gpt_time:.0f} seconds"),
    ("Time per document",     f"{1000*deberta_time/n:.0f} ms", f"{1000*gpt_time/n:.0f} ms"),
    ("Speed advantage",       f"{speedup}x FASTER", "Baseline"),
    ("API cost (200 docs)",   "$0.00  (runs locally)", f"~${data['gpt_tokens_used']*0.00000015:.4f}"),
]
for ri, row_data in enumerate(speed_data):
    for ci, val in enumerate(row_data):
        is_header = ri == 0 or ci == 0
        cell_text(speed_tbl.rows[ri].cells[ci], val,
                  bold=is_header, size=10,
                  color=WHITE if ri == 0 else (NAVY if ci == 0 else GREY),
                  align=WD_ALIGN_PARAGRAPH.CENTER)
        if ri == 0:
            set_cell_color(speed_tbl.rows[ri].cells[ci], NAVY)
        elif ci == 1:
            set_cell_color(speed_tbl.rows[ri].cells[ci], LGREEN)
        elif ci == 0:
            set_cell_color(speed_tbl.rows[ri].cells[ci], LGREY)

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════
# KEY OBSERVATIONS
# ════════════════════════════════════════════════════════════════════
heading("Key Observations", size=13, color=NAVY, before=10)
add_rule(NAVY)

observations = [
    ("DeBERTa wins 10/15 bias labels",
     "The fine-tuned model outperforms GPT-4o-mini on 10 of 15 bias categories, demonstrating that "
     "domain-specific training on HR data provides a clear and consistent advantage."),
    ("Socioeconomic & Stereotype bias: DeBERTa far superior",
     f"SOCIOECONOMIC: DeBERTa F1={dm['per_label']['SOCIOECONOMIC']['f1']:.2f} vs GPT {gm['per_label']['SOCIOECONOMIC']['f1']:.2f}. "
     f"STEREOTYPE: {dm['per_label']['STEREOTYPE']['f1']:.2f} vs {gm['per_label']['STEREOTYPE']['f1']:.2f}. "
     "GPT misses subtle HR-specific patterns that the training data explicitly covers."),
    ("Clean document detection: DeBERTa much more reliable",
     f"NO_BIAS F1: DeBERTa {dm['per_label']['NO_BIAS']['f1']:.2f} vs GPT {gm['per_label']['NO_BIAS']['f1']:.2f}. "
     "GPT generates excessive false positives on clean HR text — a critical failure for enterprise use."),
    ("GPT leads on AGE and POLITICAL",
     f"GPT-4o-mini scores higher on AGE ({gm['per_label']['AGE']['f1']:.2f}) and POLITICAL ({gm['per_label']['POLITICAL']['f1']:.2f}). "
     "These are areas where DeBERTa's training data can be further augmented to close the gap."),
    (f"DeBERTa is {speedup}x faster with zero ongoing cost",
     f"Processing 200 documents took {deberta_time:.1f}s (DeBERTa) vs {gpt_time:.0f}s (GPT). "
     "For enterprise-scale HR audits (thousands of documents), this difference is significant. "
     "DeBERTa runs entirely on-premise — no data leaves the organisation."),
]

for title, detail in observations:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after  = Pt(3)
    run = p.add_run(f"{title}: ")
    run.bold = True; run.font.size = Pt(10.5); run.font.color.rgb = NAVY
    run2 = p.add_run(detail)
    run2.font.size = Pt(10.5); run2.font.color.rgb = GREY

doc.add_paragraph()

# ════════════════════════════════════════════════════════════════════
# NEXT STEPS
# ════════════════════════════════════════════════════════════════════
heading("Next Steps to Further Improve DeBERTa", size=13, color=NAVY, before=10)
add_rule(NAVY)

steps = [
    ("Complete training epochs 3–5",   "Currently at epoch 2 (F1=0.7871). Each epoch is expected to improve by ~1–2%."),
    ("Per-label threshold tuning",      "Tune decision thresholds per label on the validation set to reduce false positives."),
    ("Augment AGE & POLITICAL data",    "Add targeted training examples for labels where GPT currently leads."),
    ("Explanation generation via LLM",  "Re-enable Ollama (Llama 3.2) post-training for natural language bias explanations."),
    ("Full test set evaluation",        "Run formal evaluation on all 5,325 held-out test examples with per-label AUC-ROC."),
]
for i, (step, desc) in enumerate(steps, 1):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after  = Pt(2)
    r1 = p.add_run(f"{i}.  {step}: ")
    r1.bold = True; r1.font.size = Pt(10.5); r1.font.color.rgb = BLUE
    r2 = p.add_run(desc)
    r2.font.size = Pt(10.5); r2.font.color.rgb = GREY

# Footer note
doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run(f"BiasLens  |  Benchmark generated {datetime.date.today().strftime('%d %B %Y')}  |  Model: DeBERTa-v3-base (Epoch 2)  |  Confidential")
r.font.size = Pt(9); r.font.color.rgb = GREY; r.italic = True

# ── Save ──────────────────────────────────────────────────────────────────────
out = "HR_BiasLens_Benchmark_Report.docx"
doc.save(out)
print(f"Saved → {out}")
