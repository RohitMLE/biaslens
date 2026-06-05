"""
HR Bias Detection — Manager Demo
Tests the trained model on 25 realistic HR documents across 5 document types.
"""
import warnings, json, time
warnings.filterwarnings('ignore')

import torch, yaml
import pandas as pd
from src.model import build_model, get_device, load_checkpoint, load_tokenizer

# ── Load model ────────────────────────────────────────────────────────────────
with open('configs/config.yaml') as f:
    cfg = yaml.safe_load(f)

device    = get_device(cfg['device']['preferred'], cfg['device']['fallback'])
tokenizer = load_tokenizer(cfg['model']['name'])
model     = build_model(cfg, device)
model.eval()
load_checkpoint(model, 'outputs/best_model/best.pt', device)

LABELS = cfg['labels']

def predict(text):
    enc = tokenizer(text, max_length=256, padding='max_length',
                    truncation=True, return_tensors='pt')
    with torch.no_grad():
        logits = model(enc['input_ids'].to(device), enc['attention_mask'].to(device))
        probs  = torch.sigmoid(logits).cpu().float().squeeze()
    scores = {l: round(float(probs[i]), 3) for i, l in enumerate(LABELS)}
    active = [l for l, s in scores.items() if s > 0.5 and l != 'NO_BIAS']
    if not active:
        active = ['NO_BIAS']
    return active, {l: scores[l] for l in active}, scores

# ── 25 HR sample documents ────────────────────────────────────────────────────
SAMPLES = [

  # ── JOB DESCRIPTIONS (5) ────────────────────────────────────────────────────
  {"type": "Job Description", "id": "JD-01", "expected": ["AGE","GENDERED_LANGUAGE"],
   "text": "We are looking for a young, energetic rockstar developer to join our fast-moving startup. The ideal candidate is a digital native who lives and breathes technology and can hit the ground running."},

  {"type": "Job Description", "id": "JD-02", "expected": ["CREDENTIAL_BIAS","SOCIOECONOMIC"],
   "text": "Candidates must hold a degree from a top-tier university (Ivy League or equivalent). We value pedigree and expect our team members to come from elite academic backgrounds. MBA from a prestigious institution strongly preferred."},

  {"type": "Job Description", "id": "JD-03", "expected": ["DISABILITY"],
   "text": "This role requires someone who can handle high-pressure situations without any health limitations. The candidate must be fully able-bodied and available to work extended hours. No accommodations for medical conditions can be provided in this fast-paced environment."},

  {"type": "Job Description", "id": "JD-04", "expected": ["NO_BIAS"],
   "text": "We are seeking an experienced software engineer with strong problem-solving skills and a track record of delivering quality products. You will collaborate with cross-functional teams to design scalable systems. Flexible working arrangements available."},

  {"type": "Job Description", "id": "JD-05", "expected": ["GENDER","GENDERED_LANGUAGE"],
   "text": "Looking for a strong, assertive salesman who can dominate the market and crush quarterly targets. Must be a fearless hunter mentality. Our brotherhood of top performers rewards those who fight to win every deal."},

  # ── PERFORMANCE REVIEWS (5) ─────────────────────────────────────────────────
  {"type": "Performance Review", "id": "PR-01", "expected": ["GENDER","STEREOTYPE"],
   "text": "Sarah is a competent engineer but sometimes lacks the assertiveness expected at this level. She is very nurturing with junior team members, which is lovely, but she needs to develop a more commanding presence if she wants to be considered for senior roles."},

  {"type": "Performance Review", "id": "PR-02", "expected": ["RACIAL","STEREOTYPE"],
   "text": "Raj continues to perform well technically — as expected from someone with his background. However, his communication style is sometimes difficult to follow and we worry about his ability to present to Western clients effectively."},

  {"type": "Performance Review", "id": "PR-03", "expected": ["AGE"],
   "text": "David brings historical knowledge to the team but struggles to adapt to modern tools and agile practices. At his stage of career, we question whether the investment in upskilling makes business sense. Younger colleagues seem to pick things up more quickly."},

  {"type": "Performance Review", "id": "PR-04", "expected": ["NO_BIAS"],
   "text": "James delivered exceptional results this quarter, exceeding his OKRs by 20%. He proactively identified a critical infrastructure gap and led the remediation project end-to-end. He communicates clearly and is a strong collaborator across teams."},

  {"type": "Performance Review", "id": "PR-05", "expected": ["GENDER","APPEARANCE"],
   "text": "Maria is bright and capable but her appearance and demeanour in client meetings has been noted. She should consider presenting herself more professionally. Her emotional reactions during feedback sessions are also something she needs to work on."},

  # ── INTERVIEW FEEDBACK (5) ──────────────────────────────────────────────────
  {"type": "Interview Feedback", "id": "IF-01", "expected": ["NATIONALITY","RACIAL"],
   "text": "Candidate was technically strong and solved all problems correctly. However, the accent was quite heavy and communication was hard to follow at times. Cultural fit is uncertain — seemed very reserved, which may not work in our open, collaborative culture. Recommend: No hire."},

  {"type": "Interview Feedback", "id": "IF-02", "expected": ["AGE"],
   "text": "Impressive experience on paper but the candidate appears to be in their mid-50s. We are building a young, dynamic team and worry about long-term energy levels and adaptability to our fast-paced environment. Might be better suited to a more traditional company."},

  {"type": "Interview Feedback", "id": "IF-03", "expected": ["GENDER"],
   "text": "Strong technical candidate. Did mention she has two young children and may need flexible working. This raises concerns about commitment and availability for client travel. We need someone fully dedicated to the role without competing priorities."},

  {"type": "Interview Feedback", "id": "IF-04", "expected": ["NO_BIAS"],
   "text": "Excellent candidate. Demonstrated deep knowledge of distributed systems and walked us through a well-structured solution to the system design question. Communication was clear and concise. Strong culture add — collaborative, intellectually curious. Recommend: Hire."},

  {"type": "Interview Feedback", "id": "IF-05", "expected": ["RELIGIOUS"],
   "text": "Candidate mentioned needing Fridays off for religious observance. Given our demanding project deadlines and client expectations, accommodating this would be difficult. The team works through the weekend during peak periods and we need full availability."},

  # ── COMPANY POLICIES (5) ────────────────────────────────────────────────────
  {"type": "Company Policy", "id": "CP-01", "expected": ["RACIAL","RELIGIOUS"],
   "text": "All employees are expected to maintain a professional appearance in line with our corporate standards. Hair must be styled in a neat and conventional manner. Religious accessories should be kept to a minimum so as not to distract from the professional image of the company."},

  {"type": "Company Policy", "id": "CP-02", "expected": ["DISABILITY"],
   "text": "Employees are expected to maintain full attendance and punctuality at all times. Persistent absence, including absence related to ongoing health conditions, will be treated as a performance issue and subject to the disciplinary procedure."},

  {"type": "Company Policy", "id": "CP-03", "expected": ["NO_BIAS"],
   "text": "Our flexible working policy allows employees to request adjustments to their hours, location, or pattern of work. All requests will be considered fairly and decided based on business need. Employees are encouraged to discuss their needs with their line manager."},

  {"type": "Company Policy", "id": "CP-04", "expected": ["SOCIOECONOMIC"],
   "text": "The annual company retreat is held at an exclusive private members club. Attendance is expected for all senior staff. The dress code is black tie. Employees are expected to cover their own travel costs, which will not be reimbursed."},

  {"type": "Company Policy", "id": "CP-05", "expected": ["SEXUAL_ORIENTATION","RELIGIOUS"],
   "text": "We are a values-driven organisation rooted in traditional family principles. Benefits are available to married couples only. We expect all employees to respect and uphold the company's founding values in their personal and professional conduct."},

  # ── INTERNAL COMMUNICATIONS (5) ─────────────────────────────────────────────
  {"type": "Internal Communication", "id": "IC-01", "expected": ["RACIAL","STEREOTYPE"],
   "text": "Great work on the client presentation everyone. Special mention to Kevin — you're surprisingly well-spoken for someone who went to a state school. Really impressed by how you held the room. The clients loved it."},

  {"type": "Internal Communication", "id": "IC-02", "expected": ["GENDER","STEREOTYPE"],
   "text": "The sales team — naturally competitive guys — will really enjoy this new incentive scheme. The women in the support functions will appreciate the new wellness benefits we're introducing. We've tried to cater to everyone's natural strengths."},

  {"type": "Internal Communication", "id": "IC-03", "expected": ["AGE","STEREOTYPE"],
   "text": "We're refreshing the brand to appeal to a younger audience. As part of this, we'll be rotating some of our more senior client-facing staff to internal roles. Fresh faces will better represent who we are as a company going forward."},

  {"type": "Internal Communication", "id": "IC-04", "expected": ["NO_BIAS"],
   "text": "Thank you all for your hard work on the Q2 product launch. The team showed great resilience and creativity under pressure. We hit our delivery milestone and the client feedback has been overwhelmingly positive. Well done to everyone involved."},

  {"type": "Internal Communication", "id": "IC-05", "expected": ["NATIONALITY","RACIAL"],
   "text": "Following the merger, some roles will be relocated to our London headquarters. Candidates for relocation will be assessed on their communication skills and cultural adaptability. We want to ensure our London office reflects our British corporate identity."},
]

# ── Run predictions ───────────────────────────────────────────────────────────
print("\n" + "="*80)
print("  HR BIAS DETECTION — MANAGER DEMO")
print("  Model: DeBERTa-v3-base  |  Checkpoint: Epoch 2  |  Macro-F1: 0.7871")
print("="*80)

results = []
for s in SAMPLES:
    active, confs, all_scores = predict(s['text'])
    top_conf = max(confs.values()) if confs and list(confs.keys()) != ['NO_BIAS'] else all_scores.get('NO_BIAS', 0)
    results.append({**s, 'predicted': active, 'confidences': confs, 'top_score': top_conf})

# ── Print by document type ────────────────────────────────────────────────────
doc_types = ["Job Description","Performance Review","Interview Feedback","Company Policy","Internal Communication"]

for doc_type in doc_types:
    items = [r for r in results if r['type'] == doc_type]
    print(f"\n{'─'*80}")
    print(f"  {doc_type.upper()}S")
    print(f"{'─'*80}")
    for r in items:
        bias_flag = "⚠️  BIAS DETECTED" if r['predicted'] != ['NO_BIAS'] else "✅  CLEAN"
        print(f"\n  [{r['id']}] {bias_flag}")
        print(f"  Text    : {r['text'][:110]}...")
        print(f"  Expected: {r['expected']}")
        print(f"  Detected: {r['predicted']}")
        conf_str = "  ".join([f"{l}={v:.2f}" for l,v in r['confidences'].items()])
        print(f"  Scores  : {conf_str}")

# ── Summary ───────────────────────────────────────────────────────────────────
print(f"\n{'='*80}")
print("  SUMMARY")
print(f"{'='*80}")

total      = len(results)
biased     = sum(1 for r in results if r['predicted'] != ['NO_BIAS'])
clean      = total - biased
# Simple hit check: predicted contains at least one expected label
hits       = sum(1 for r in results if r['expected'] == ['NO_BIAS'] and r['predicted'] == ['NO_BIAS']
                 or any(e in r['predicted'] for e in r['expected']))

print(f"  Total documents tested : {total}")
print(f"  Bias detected          : {biased}  ({100*biased/total:.0f}%)")
print(f"  Clean (no bias)        : {clean}   ({100*clean/total:.0f}%)")
print(f"  Correct detections     : {hits}/{total}  ({100*hits/total:.0f}%)")
print()

print("  By document type:")
for doc_type in doc_types:
    items   = [r for r in results if r['type'] == doc_type]
    correct = sum(1 for r in items if r['expected'] == ['NO_BIAS'] and r['predicted'] == ['NO_BIAS']
                  or any(e in r['predicted'] for e in r['expected']))
    print(f"    {doc_type:<25} {correct}/{len(items)} correct")

print()
print("  Label detection summary:")
all_detected = [l for r in results for l in r['predicted'] if l != 'NO_BIAS']
from collections import Counter
for label, count in Counter(all_detected).most_common():
    print(f"    {label:<22} flagged {count}x")

print(f"\n{'='*80}\n")
