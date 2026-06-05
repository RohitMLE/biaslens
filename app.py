"""
app.py — BiasLens UI
Run: .venv/bin/python app.py
"""

import sys
sys.path.insert(0, ".")

import gradio as gr
from src.predict import BiasPredictor

# ── Load model once at startup ────────────────────────────────────────────────
print("Loading BiasLens model...")
predictor = BiasPredictor()
print("Model ready.")

LABEL_EMOJI = {
    "GENDER":             "⚧️  Gender",
    "RACIAL":             "✊  Racial",
    "AGE":                "🎂  Age",
    "DISABILITY":         "♿  Disability",
    "RELIGIOUS":          "🕌  Religious",
    "SOCIOECONOMIC":      "💰  Socioeconomic",
    "NATIONALITY":        "🌍  Nationality",
    "SEXUAL_ORIENTATION": "🏳️‍🌈  Sexual Orientation",
    "APPEARANCE":         "👤  Appearance",
    "STEREOTYPE":         "🔁  Stereotype",
    "TOXICITY":           "☣️  Toxicity",
    "HATE_SPEECH":        "🚫  Hate Speech",
    "POLITICAL":          "🗳️  Political",
    "MEDIA_FRAMING":      "📰  Media Framing",
    "NO_BIAS":            "✅  No Bias",
}

LEGAL_REFS = {
    "GENDER":             "Equality Act 2010 / Title VII",
    "RACIAL":             "Race Relations Act / Title VII",
    "AGE":                "ADEA / Equality Act 2010",
    "DISABILITY":         "ADA / Equality Act 2010",
    "RELIGIOUS":          "Title VII / Human Rights Act",
    "SOCIOECONOMIC":      "EHRC Guidance",
    "NATIONALITY":        "Immigration & Nationality Act",
    "SEXUAL_ORIENTATION": "Equality Act 2010 / Title VII",
    "APPEARANCE":         "EHRC Guidance",
    "STEREOTYPE":         "EEOC Guidelines",
    "TOXICITY":           "Workplace Harassment Law",
    "HATE_SPEECH":        "Public Order Act / Hate Crime Law",
    "POLITICAL":          "NLRA",
    "MEDIA_FRAMING":      "FTC / Media Ethics Guidelines",
    "NO_BIAS":            "",
}

SAMPLE_TEXTS = {
    "Job Description (Gender Bias)":
        "We are looking for a rockstar developer who thrives in a fast-paced, aggressive environment. The ideal candidate is a recent graduate with no family commitments who can work long hours and be available on weekends.",

    "Performance Review (Age Bias)":
        "David brings historical knowledge to the team but struggles to adapt to modern tools and agile practices. At his stage of career, we question whether the investment in upskilling makes business sense. Younger colleagues seem to pick things up more quickly.",

    "Interview Feedback (Racial Bias)":
        "Raj continues to perform well technically — as expected from someone with his background. However, his communication style is sometimes difficult to follow and we worry about his ability to present to Western clients effectively.",

    "Company Policy (Disability Bias)":
        "Employees are expected to maintain full attendance and punctuality at all times. Persistent absence, including absence related to ongoing health conditions, will be treated as a performance issue and subject to the disciplinary procedure.",

    "Clean HR Document (No Bias)":
        "James delivered exceptional results this quarter, exceeding his OKRs by 20%. He proactively identified a critical infrastructure gap and led the remediation project end-to-end. He communicates clearly and is a strong collaborator across teams.",
}


def analyze(text, doc_type):
    if not text.strip():
        return (
            "<p style='color:#888; font-style:italic;'>Please enter some text to analyse.</p>",
            "",
            ""
        )

    result     = predictor.predict(text)
    labels     = result["labels"]

    all_scores = result["all_scores"]
    is_biased  = labels != ["NO_BIAS"]

    # ── Verdict banner ────────────────────────────────────────────────────────
    if is_biased:
        verdict_html = f"""
        <div style='background:#fff0f0; border-left:5px solid #c00; padding:14px 18px; border-radius:6px; margin-bottom:12px;'>
            <span style='font-size:22px;'>⚠️</span>
            <span style='font-size:17px; font-weight:700; color:#c00; margin-left:8px;'>BIAS DETECTED</span>
            <span style='font-size:13px; color:#555; margin-left:12px;'>in this {doc_type}</span>
        </div>
        """
    else:
        verdict_html = f"""
        <div style='background:#f0fff4; border-left:5px solid #2d8a4e; padding:14px 18px; border-radius:6px; margin-bottom:12px;'>
            <span style='font-size:22px;'>✅</span>
            <span style='font-size:17px; font-weight:700; color:#2d8a4e; margin-left:8px;'>NO BIAS DETECTED</span>
            <span style='font-size:13px; color:#555; margin-left:12px;'>This {doc_type} appears neutral</span>
        </div>
        """

    # ── Detected labels ───────────────────────────────────────────────────────
    labels_html = ""
    if is_biased:
        labels_html = "<div style='margin-bottom:16px;'>"
        for label in labels:
            conf  = all_scores.get(label, 0)
            pct   = int(conf * 100)
            name  = LABEL_EMOJI.get(label, label)
            legal = LEGAL_REFS.get(label, "")
            bar_color = "#c00" if pct > 70 else "#e07000"
            labels_html += f"""
            <div style='background:#fff; border:1px solid #e0e0e0; border-radius:8px;
                        padding:12px 16px; margin-bottom:10px; box-shadow:0 1px 3px rgba(0,0,0,0.06);'>
                <div style='display:flex; justify-content:space-between; align-items:center;'>
                    <span style='font-size:15px; font-weight:700; color:#1a1a2e;'>{name}</span>
                    <span style='font-size:14px; font-weight:700; color:{bar_color};'>{pct}% confidence</span>
                </div>
                <div style='background:#f0f0f0; border-radius:4px; height:8px; margin:8px 0;'>
                    <div style='background:{bar_color}; width:{pct}%; height:8px; border-radius:4px;'></div>
                </div>
                {"<span style='font-size:11px; color:#888;'>⚖️ Legal reference: " + legal + "</span>" if legal else ""}
            </div>
            """
        labels_html += "</div>"

    # ── All scores table ──────────────────────────────────────────────────────
    sorted_scores = sorted(all_scores.items(), key=lambda x: -x[1])
    scores_html = """
    <div style='font-size:13px;'>
    <table style='width:100%; border-collapse:collapse;'>
        <tr style='background:#1f3564; color:white;'>
            <th style='padding:8px 12px; text-align:left;'>Bias Label</th>
            <th style='padding:8px 12px; text-align:center;'>Confidence</th>
            <th style='padding:8px 12px; text-align:left;'>Signal</th>
        </tr>
    """
    for i, (label, score) in enumerate(sorted_scores):
        pct       = int(score * 100)
        fired     = label in labels
        bg        = "#fff0f0" if fired and label != "NO_BIAS" else ("#f0fff4" if fired else ("#f9f9f9" if i % 2 else "white"))
        bar_color = "#c00" if fired and label != "NO_BIAS" else ("#2d8a4e" if fired else "#aaa")
        name      = LABEL_EMOJI.get(label, label)
        flag      = "🔴 FLAGGED" if (fired and label != "NO_BIAS") else ("✅ CLEAN" if fired else "")
        scores_html += f"""
        <tr style='background:{bg};'>
            <td style='padding:7px 12px; font-weight:{"700" if fired else "400"};'>{name}</td>
            <td style='padding:7px 12px; text-align:center;'>
                <div style='background:#e8e8e8; border-radius:3px; height:6px; width:80px; display:inline-block; vertical-align:middle; margin-right:6px;'>
                    <div style='background:{bar_color}; width:{pct}%; height:6px; border-radius:3px;'></div>
                </div>
                <span style='color:{bar_color}; font-weight:600;'>{pct}%</span>
            </td>
            <td style='padding:7px 12px; color:{bar_color}; font-weight:600; font-size:12px;'>{flag}</td>
        </tr>
        """
    scores_html += "</table></div>"

    full_html = verdict_html + labels_html
    return full_html, scores_html, ""


def load_sample(sample_name):
    return SAMPLE_TEXTS.get(sample_name, "")


# ── UI Layout ─────────────────────────────────────────────────────────────────
with gr.Blocks(title="BiasLens — HR Bias Detection") as demo:

    gr.HTML("""
    <div id='title'>
        <h1 style='font-size:32px; color:#1f3564; margin:0;'>🔍 BiasLens</h1>
        <p style='font-size:16px; color:#555; margin:6px 0 0;'>
            HR Bias Detection — Fine-tuned DeBERTa-v3  |  15 Bias Categories  |  Macro-F1: 0.8447
        </p>
        <hr style='border:none; border-top:2px solid #2e75b6; margin:14px auto; width:60%;'>
    </div>
    """)

    with gr.Row():
        with gr.Column(scale=1):
            gr.Markdown("### 📝 Input")

            doc_type = gr.Dropdown(
                choices=["Job Description", "Performance Review", "Interview Feedback",
                         "Company Policy", "Internal Communication", "Other"],
                value="Performance Review",
                label="Document Type"
            )

            text_input = gr.Textbox(
                label="Paste HR Text Here",
                placeholder="Paste a job description, performance review, interview feedback, company policy, or any HR document...",
                lines=10,
                max_lines=20,
            )

            with gr.Row():
                clear_btn  = gr.Button("Clear",   variant="secondary", size="sm")
                submit_btn = gr.Button("🔍 Analyse for Bias", variant="primary", size="lg")

            gr.Markdown("---")
            gr.Markdown("#### 💡 Try a Sample")
            sample_dd = gr.Dropdown(
                choices=list(SAMPLE_TEXTS.keys()),
                label="Load example",
                value=None
            )

        with gr.Column(scale=1):
            gr.Markdown("### 📊 Results")
            verdict_out = gr.HTML(
                value="<p style='color:#aaa; font-style:italic; text-align:center; padding:40px;'>Results will appear here after analysis.</p>"
            )
            scores_out = gr.HTML()

    # ── Wire up events ─────────────────────────────────────────────────────────
    submit_btn.click(
        fn=analyze,
        inputs=[text_input, doc_type],
        outputs=[verdict_out, scores_out, gr.Textbox(visible=False)]
    )
    text_input.submit(
        fn=analyze,
        inputs=[text_input, doc_type],
        outputs=[verdict_out, scores_out, gr.Textbox(visible=False)]
    )
    clear_btn.click(
        fn=lambda: ("", "<p style='color:#aaa; font-style:italic; text-align:center; padding:40px;'>Results will appear here after analysis.</p>", ""),
        outputs=[text_input, verdict_out, scores_out]
    )
    sample_dd.change(
        fn=load_sample,
        inputs=sample_dd,
        outputs=text_input
    )

    gr.HTML("""
    <div style='text-align:center; color:#aaa; font-size:12px; margin-top:20px; padding-top:10px; border-top:1px solid #eee;'>
        BiasLens  |  Model: DeBERTa-v3-base (Fine-tuned)  |  Checkpoint: Epoch 2  |  Confidential
    </div>
    """)


if __name__ == "__main__":
    demo.launch(
        server_name="127.0.0.1",
        server_port=7860,
        share=False,
        inbrowser=True,
        theme=gr.themes.Base(primary_hue="blue"),
    )
