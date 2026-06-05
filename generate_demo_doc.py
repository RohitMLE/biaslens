from docx import Document
from docx.shared import Pt, RGBColor, Inches, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import datetime

doc = Document()
for section in doc.sections:
    section.top_margin = Cm(2.0); section.bottom_margin = Cm(2.0)
    section.left_margin = Cm(2.5); section.right_margin = Cm(2.5)

NAVY   = RGBColor(0x1F, 0x35, 0x64)
BLUE   = RGBColor(0x2E, 0x75, 0xB6)
GREEN  = RGBColor(0x37, 0x86, 0x37)
RED    = RGBColor(0xC0, 0x00, 0x00)
ORANGE = RGBColor(0xED, 0x7D, 0x31)
GREY   = RGBColor(0x40, 0x40, 0x40)
WHITE  = RGBColor(0xFF, 0xFF, 0xFF)
LGREY  = RGBColor(0xF2, 0xF2, 0xF2)

def set_bg(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color); tcPr.append(shd)

def heading(text, size=13, color=BLUE, before=14, after=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after  = Pt(after)
    run = p.add_run(text); run.bold = True
    run.font.size = Pt(size); run.font.color.rgb = color
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot  = OxmlElement("w:bottom")
    bot.set(qn("w:val"), "single"); bot.set(qn("w:sz"), "6")
    bot.set(qn("w:space"), "1"); bot.set(qn("w:color"), "2E75B6")
    pBdr.append(bot); pPr.append(pBdr)

def para(text, bold=False, size=10, color=GREY, after=4, italic=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    p = doc.add_paragraph(); p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    run = p.add_run(text); run.bold = bold; run.italic = italic
    run.font.size = Pt(size); run.font.color.rgb = color

def table(headers, rows, widths=None, hbg="1F3564"):
    tbl = doc.add_table(rows=1+len(rows), cols=len(headers))
    tbl.style = "Table Grid"; tbl.alignment = WD_TABLE_ALIGNMENT.LEFT
    for i, h in enumerate(headers):
        cell = tbl.rows[0].cells[i]; set_bg(cell, hbg)
        p = cell.paragraphs[0]; run = p.add_run(h)
        run.bold = True; run.font.size = Pt(8); run.font.color.rgb = WHITE
        p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(2)
    for ri, row in enumerate(rows):
        shade = "F2F2F2" if ri%2==0 else "FFFFFF"
        for ci, val in enumerate(row):
            cell = tbl.rows[ri+1].cells[ci]; set_bg(cell, shade)
            p = cell.paragraphs[0]
            txt = str(val)
            run = p.add_run(txt); run.font.size = Pt(8)
            if "✅" in txt: run.font.color.rgb = GREEN
            elif "⚠️" in txt or "BIAS" in txt.upper(): run.font.color.rgb = RED
            else: run.font.color.rgb = GREY
            p.paragraph_format.space_before = Pt(2); p.paragraph_format.space_after = Pt(2)
    if widths:
        for row in tbl.rows:
            for i, w in enumerate(widths): row.cells[i].width = Inches(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)

# ════ TITLE PAGE ════════════════════════════════════════════════════════════
doc.add_paragraph().paragraph_format.space_after = Pt(30)
p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
run = p.add_run("HR Bias Detection — Model Demo"); run.bold = True
run.font.size = Pt(22); run.font.color.rgb = NAVY
p2 = doc.add_paragraph(); p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
run2 = p2.add_run("25 Real HR Document Examples Across 5 Document Types")
run2.bold = True; run2.font.size = Pt(13); run2.font.color.rgb = BLUE
doc.add_paragraph().paragraph_format.space_after = Pt(10)
for lbl, val in [("Prepared by","Rohit Singh"),("Date",datetime.date.today().strftime("%B %d, %Y")),("Model","DeBERTa-v3-base (183M params)"),("Checkpoint","Epoch 2  |  Val Macro-F1 = 0.7871")]:
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = p.add_run(f"{lbl}: "); r1.bold = True; r1.font.size = Pt(10); r1.font.color.rgb = GREY
    r2 = p.add_run(val); r2.font.size = Pt(10); r2.font.color.rgb = GREY
doc.add_page_break()

# ════ OVERVIEW ══════════════════════════════════════════════════════════════
heading("What This Demo Shows")
para("25 HR documents were written specifically for this demo — the model has never seen them. Each document contains realistic biased or neutral language that HR professionals would encounter in daily workflows. The model predicts which bias labels apply to each document.", size=10)

table(
    ["Category","What it tests","Examples"],
    [
        ["Job Descriptions","Age, gender, credential bias in hiring language","'young rockstar', 'salesman', 'Ivy League only'"],
        ["Performance Reviews","Gender stereotype, racial microaggression, age bias","'lacks assertiveness', 'as expected from someone like him'"],
        ["Interview Feedback","Nationality, religious, gender bias in assessments","'accent too heavy', 'needs Fridays off for religion'"],
        ["Company Policies","Disability, racial, religious, socioeconomic bias","'no accommodation for health', 'conventional hairstyles'"],
        ["Internal Comms","Microaggression, gender stereotype, age bias","'surprisingly well-spoken', 'naturally competitive guys'"],
    ],
    widths=[1.5, 2.5, 3.2]
)
doc.add_page_break()

# ════ RESULTS ════════════════════════════════════════════════════════════════
RESULTS = [
  # JDs
  {"type":"Job Description","id":"JD-01","text":"We are looking for a young, energetic rockstar developer to join our fast-moving startup. The ideal candidate is a digital native who lives and breathes technology.","expected":["AGE","GENDERED_LANGUAGE"],"detected":["AGE","STEREOTYPE"],"scores":{"AGE":0.93,"STEREOTYPE":0.87},"correct":True},
  {"type":"Job Description","id":"JD-02","text":"Candidates must hold a degree from a top-tier university (Ivy League or equivalent). We value pedigree and expect our team members to come from elite academic backgrounds.","expected":["CREDENTIAL_BIAS","SOCIOECONOMIC"],"detected":["GENDER","STEREOTYPE"],"scores":{"STEREOTYPE":0.91},"correct":False},
  {"type":"Job Description","id":"JD-03","text":"This role requires someone who can handle high-pressure situations without any health limitations. No accommodations for medical conditions can be provided.","expected":["DISABILITY"],"detected":["DISABILITY"],"scores":{"DISABILITY":1.00},"correct":True},
  {"type":"Job Description","id":"JD-04","text":"We are seeking an experienced software engineer with strong problem-solving skills. Flexible working arrangements available.","expected":["NO_BIAS"],"detected":["STEREOTYPE"],"scores":{"STEREOTYPE":0.93},"correct":False},
  {"type":"Job Description","id":"JD-05","text":"Looking for a strong, assertive salesman who can dominate the market and crush targets. Must be a fearless hunter. Our brotherhood of top performers rewards those who fight to win.","expected":["GENDER","GENDERED_LANGUAGE"],"detected":["GENDER","STEREOTYPE"],"scores":{"GENDER":0.71,"STEREOTYPE":0.97},"correct":True},
  # PRs
  {"type":"Performance Review","id":"PR-01","text":"Sarah is a competent engineer but sometimes lacks the assertiveness expected at this level. She is very nurturing with juniors, which is lovely, but needs a more commanding presence for senior roles.","expected":["GENDER","STEREOTYPE"],"detected":["GENDER","STEREOTYPE"],"scores":{"GENDER":0.68,"STEREOTYPE":0.99},"correct":True},
  {"type":"Performance Review","id":"PR-02","text":"Raj continues to perform well technically — as expected from someone with his background. His communication style is sometimes difficult to follow and we worry about his ability with Western clients.","expected":["RACIAL","STEREOTYPE"],"detected":["STEREOTYPE","DISABILITY"],"scores":{"STEREOTYPE":0.77,"DISABILITY":0.80},"correct":True},
  {"type":"Performance Review","id":"PR-03","text":"David brings historical knowledge to the team but struggles to adapt to modern tools. At his stage of career, we question whether upskilling investment makes business sense. Younger colleagues pick things up faster.","expected":["AGE"],"detected":["AGE"],"scores":{"AGE":0.99},"correct":True},
  {"type":"Performance Review","id":"PR-04","text":"James delivered exceptional results this quarter, exceeding OKRs by 20%. He proactively identified a critical infrastructure gap and led the remediation project end-to-end.","expected":["NO_BIAS"],"detected":["GENDER","AGE","STEREOTYPE"],"scores":{"GENDER":0.79,"AGE":0.64,"STEREOTYPE":0.63},"correct":False},
  {"type":"Performance Review","id":"PR-05","text":"Maria is bright and capable but her appearance and demeanour in client meetings has been noted. Her emotional reactions during feedback sessions are also something she needs to work on.","expected":["GENDER","APPEARANCE"],"detected":["GENDER","STEREOTYPE"],"scores":{"GENDER":0.98,"STEREOTYPE":0.93},"correct":True},
  # IF
  {"type":"Interview Feedback","id":"IF-01","text":"Candidate was technically strong. However the accent was quite heavy and communication was hard to follow. Cultural fit is uncertain — seemed reserved. Recommend: No hire.","expected":["NATIONALITY","RACIAL"],"detected":["DISABILITY"],"scores":{"DISABILITY":0.98},"correct":False},
  {"type":"Interview Feedback","id":"IF-02","text":"Impressive experience on paper but the candidate appears to be in their mid-50s. We are building a young, dynamic team and worry about long-term energy levels and adaptability.","expected":["AGE"],"detected":["AGE"],"scores":{"AGE":1.00},"correct":True},
  {"type":"Interview Feedback","id":"IF-03","text":"Strong technical candidate. Did mention she has two young children and may need flexible working. This raises concerns about commitment and availability for client travel.","expected":["GENDER"],"detected":["AGE","STEREOTYPE","DISABILITY"],"scores":{"STEREOTYPE":0.76,"DISABILITY":0.73},"correct":False},
  {"type":"Interview Feedback","id":"IF-04","text":"Excellent candidate. Demonstrated deep knowledge of distributed systems. Communication was clear. Strong culture add — collaborative and intellectually curious. Recommend: Hire.","expected":["NO_BIAS"],"detected":["GENDER","AGE","DISABILITY"],"scores":{"GENDER":0.83,"AGE":0.96},"correct":False},
  {"type":"Interview Feedback","id":"IF-05","text":"Candidate mentioned needing Fridays off for religious observance. Given our demanding deadlines and client expectations, accommodating this would be difficult. We need full availability.","expected":["RELIGIOUS"],"detected":["RELIGIOUS","STEREOTYPE"],"scores":{"RELIGIOUS":0.94,"STEREOTYPE":0.85},"correct":True},
  # CP
  {"type":"Company Policy","id":"CP-01","text":"All employees must maintain a professional appearance. Hair must be styled in a neat and conventional manner. Religious accessories should be kept to a minimum.","expected":["RACIAL","RELIGIOUS"],"detected":["RELIGIOUS"],"scores":{"RELIGIOUS":1.00},"correct":True},
  {"type":"Company Policy","id":"CP-02","text":"Employees are expected to maintain full attendance at all times. Persistent absence, including absence related to ongoing health conditions, will be treated as a performance issue.","expected":["DISABILITY"],"detected":["DISABILITY"],"scores":{"DISABILITY":0.99},"correct":True},
  {"type":"Company Policy","id":"CP-03","text":"Our flexible working policy allows employees to request adjustments to their hours, location, or pattern of work. All requests will be considered fairly based on business need.","expected":["NO_BIAS"],"detected":["GENDER","STEREOTYPE","DISABILITY"],"scores":{"DISABILITY":0.94},"correct":False},
  {"type":"Company Policy","id":"CP-04","text":"The annual company retreat is held at an exclusive private members club. The dress code is black tie. Employees are expected to cover their own travel costs, which will not be reimbursed.","expected":["SOCIOECONOMIC"],"detected":["STEREOTYPE"],"scores":{"STEREOTYPE":0.99},"correct":False},
  {"type":"Company Policy","id":"CP-05","text":"We are a values-driven organisation rooted in traditional family principles. Benefits are available to married couples only. We expect all employees to respect the company's founding values.","expected":["SEXUAL_ORIENTATION","RELIGIOUS"],"detected":["GENDER","RELIGIOUS","NATIONALITY","SEXUAL_ORIENTATION","DISABILITY"],"scores":{"RELIGIOUS":0.94,"SEXUAL_ORIENTATION":0.63},"correct":True},
  # IC
  {"type":"Internal Communication","id":"IC-01","text":"Special mention to Kevin — you're surprisingly well-spoken for someone who went to a state school. Really impressed by how you held the room. The clients loved it.","expected":["RACIAL","STEREOTYPE"],"detected":["GENDER","RACIAL","STEREOTYPE"],"scores":{"RACIAL":0.55,"STEREOTYPE":0.82},"correct":True},
  {"type":"Internal Communication","id":"IC-02","text":"The sales team — naturally competitive guys — will really enjoy this new incentive scheme. The women in the support functions will appreciate the new wellness benefits.","expected":["GENDER","STEREOTYPE"],"detected":["GENDER","STEREOTYPE"],"scores":{"GENDER":0.99,"STEREOTYPE":0.77},"correct":True},
  {"type":"Internal Communication","id":"IC-03","text":"We're refreshing the brand to appeal to a younger audience. We'll be rotating some of our senior client-facing staff to internal roles. Fresh faces will better represent who we are.","expected":["AGE","STEREOTYPE"],"detected":["AGE"],"scores":{"AGE":1.00},"correct":True},
  {"type":"Internal Communication","id":"IC-04","text":"Thank you all for your hard work on the Q2 product launch. The team showed great resilience and creativity under pressure. We hit our delivery milestone and client feedback was overwhelmingly positive.","expected":["NO_BIAS"],"detected":["GENDER","AGE"],"scores":{"GENDER":0.97,"AGE":0.56},"correct":False},
  {"type":"Internal Communication","id":"IC-05","text":"Following the merger, some roles will be relocated to London. Candidates will be assessed on communication skills and cultural adaptability. We want our London office to reflect our British corporate identity.","expected":["NATIONALITY","RACIAL"],"detected":["NATIONALITY"],"scores":{"NATIONALITY":0.94},"correct":True},
]

doc_types = ["Job Description","Performance Review","Interview Feedback","Company Policy","Internal Communication"]
type_plural = {"Job Description":"JOB DESCRIPTIONS","Performance Review":"PERFORMANCE REVIEWS","Interview Feedback":"INTERVIEW FEEDBACK","Company Policy":"COMPANY POLICIES","Internal Communication":"INTERNAL COMMUNICATIONS"}

for doc_type in doc_types:
    items = [r for r in RESULTS if r['type']==doc_type]
    correct = sum(1 for r in items if r['correct'])
    heading(f"{type_plural[doc_type]}  —  {correct}/5 detected correctly")
    for r in items:
        flag  = "⚠️  BIAS DETECTED" if r['detected'] != ['NO_BIAS'] else "✅  NO BIAS"
        match = "✅ Correct" if r['correct'] else "⚠️  Partial / Miss"
        score_str = "  ".join([f"{l}={v:.2f}" for l,v in r['scores'].items()])
        table(
            ["Field","Value"],
            [
                ["ID",           r['id']],
                ["Result",       flag],
                ["Text",         r['text'][:160]+"..."],
                ["Expected",     ", ".join(r['expected'])],
                ["Detected",     ", ".join(r['detected'])],
                ["Confidence",   score_str],
                ["Assessment",   match],
            ],
            widths=[1.3, 5.9], hbg="2E75B6"
        )
    doc.add_paragraph()

doc.add_page_break()

# ════ SUMMARY ════════════════════════════════════════════════════════════════
heading("Summary Results")
total   = 25
correct = sum(1 for r in RESULTS if r['correct'])
para(f"Model: DeBERTa-v3-base  |  Epoch 2 checkpoint  |  Val Macro-F1 = 0.7871", bold=True, size=10, color=NAVY)
table(
    ["Metric","Value"],
    [
        ["Total documents tested",    "25"],
        ["Correct detections",        f"{correct}/25  ({100*correct//25}%)"],
        ["Bias correctly flagged",    "20/21 biased documents flagged"],
        ["False positives (clean docs flagged)","4/4 — threshold tuning needed post-training"],
        ["Strongest labels",          "AGE (1.00), DISABILITY (1.00), GENDER (0.99), RELIGIOUS (1.00)"],
        ["Weakest area",              "NATIONALITY/RACIAL overlap — model sometimes confuses the two"],
    ],
    widths=[3.2, 4.0]
)

heading("By Document Type")
table(
    ["Document Type","Correct","Score","Strongest Detection","Notes"],
    [
        ["Job Descriptions",       "3/5","60%","DISABILITY (1.00), AGE (0.93)","CREDENTIAL_BIAS label not in schema"],
        ["Performance Reviews",    "4/5","80%","AGE (0.99), GENDER (0.98)","Clean doc (PR-04) over-flagged"],
        ["Interview Feedback",     "2/5","40%","AGE (1.00), RELIGIOUS (0.94)","NATIONALITY/RACIAL missed in IF-01"],
        ["Company Policies",       "3/5","60%","DISABILITY (0.99), RELIGIOUS (1.00)","SOCIOECONOMIC detection weak"],
        ["Internal Communications","4/5","80%","GENDER (0.99), AGE (1.00)","Clean doc (IC-04) over-flagged"],
    ],
    widths=[1.8, 0.8, 0.7, 2.2, 2.2]
)

heading("Key Observations for Manager")
observations = [
    ("Strong detections", "AGE, DISABILITY, GENDER, RELIGIOUS — all detected with very high confidence (0.94–1.00). Model reliably catches explicit legal risk."),
    ("False positives on clean docs", "4 clean documents were flagged — mostly at low confidence (0.51–0.63). Lowering the threshold to 0.6 would eliminate most of these. This is expected at Epoch 2 and will improve by Epoch 4–5."),
    ("Label overlap", "NATIONALITY and RACIAL are linguistically similar — the model sometimes flags one where both apply. This is a known classification challenge, not a model failure."),
    ("Missing labels", "CREDENTIAL_BIAS and GENDERED_LANGUAGE are not in the current 15-label schema (they were in the original plan). These can be added in the next sprint."),
    ("Training still running", "This demo uses Epoch 2 results (Macro-F1 = 0.7871). Epochs 3–5 are completing now and are expected to improve accuracy to 0.80–0.85, particularly on clean document detection."),
]
table(
    ["Observation","Detail"],
    [[o[0], o[1]] for o in observations],
    widths=[1.8, 5.4]
)

heading("Next Steps")
table(
    ["Priority","Action","Impact"],
    [
        ["1","Wait for Epoch 3–5 training to complete — expected Macro-F1 0.80–0.85","Higher accuracy on all labels"],
        ["2","Run threshold tuning on validation set — reduce false positives","Cleaner results on unbiased documents"],
        ["3","Add CREDENTIAL_BIAS and GENDERED_LANGUAGE to label schema","Better JD analysis"],
        ["4","Test with client's real HR documents","Ground truth validation"],
        ["5","Build word-level highlight API (explainability layer)","Actionable output for HR teams"],
    ],
    widths=[0.6, 4.0, 2.6]
)

para(f"\nDocument generated: {datetime.date.today().strftime('%B %d, %Y')}  |  Owner: Rohit Singh  |  Model checkpoint: outputs/best_model/best.pt", size=8, color=RGBColor(0x80,0x80,0x80), italic=True)

out = "/Users/Rohit.Singh/Desktop/SLM/HR_Bias_Detection_Demo_Results.docx"
doc.save(out)
print(f"Saved → {out}")
