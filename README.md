# 🔍 BiasLens — AI-Powered HR Bias Detection Platform

> Fine-tuned DeBERTa-v3-base that outperforms GPT-4 Turbo by **+27.6% F1** on HR bias detection — at **1064× the speed** and **zero API cost**.

**Live Demo:** https://biaslens-ui.vercel.app

---

## 🏆 Benchmark Results

**BiasLens (DeBERTa-v3) vs GPT-4 Turbo** — 200 HR documents · 15 bias labels

| Metric | BiasLens | GPT-4 Turbo | Advantage |
|---|---|---|---|
| **Macro F1** | **0.8025** | 0.6289 | **+27.6%** ✅ |
| Precision | 0.7234 | 0.5525 | +30.9% |
| Recall | 0.9382 | 0.8282 | +13.3% |
| **Speed** | **4.8s** | 5121s | **1064× faster** ⚡ |
| **Cost per run** | **$0.00** | ~$0.60 | **Free** 💰 |
| **Label wins** | **11/15** | 4/15 | — |

**BiasLens vs GPT-4o** — +21.2% F1 advantage

---

## 🏷️ Per-Label Performance vs GPT-4 Turbo

| Label | BiasLens F1 | GPT-4 Turbo F1 | Winner |
|---|---|---|---|
| GENDER | **0.9362** | 0.7579 | 🟢 BiasLens |
| RACIAL | **0.8400** | 0.7292 | 🟢 BiasLens |
| SOCIOECONOMIC | **1.0000** | 0.7333 | 🟢 BiasLens |
| TOXICITY | **0.5625** | 0.2444 | 🟢 BiasLens |
| RELIGIOUS | 0.7660 | **0.7826** | 🔵 GPT-4 Turbo |
| NO_BIAS | **0.9655** | 0.3784 | 🟢 BiasLens |
| AGE | 0.8000 | **0.9565** | 🔵 GPT-4 Turbo |
| NATIONALITY | **0.5714** | 0.3429 | 🟢 BiasLens |
| STEREOTYPE | **0.8608** | 0.2411 | 🟢 BiasLens |
| MEDIA_FRAMING | **1.0000** | 0.9474 | 🟢 BiasLens |
| SEXUAL_ORIENTATION | 0.6429 | **0.6667** | 🔵 GPT-4 Turbo |
| APPEARANCE | **1.0000** | 0.6000 | 🟢 BiasLens |
| DISABILITY | 0.8800 | **0.9000** | 🔵 GPT-4 Turbo |
| HATE_SPEECH | **0.5455** | 0.5128 | 🟢 BiasLens |
| POLITICAL | **0.6667** | 0.6400 | 🟢 BiasLens |

---

## 🧠 Model

- **Architecture:** DeBERTa-v3-base (183.8M parameters)
- **Task:** Multi-label classification (15 HR bias labels)
- **Training:** 5 epochs, best checkpoint at Epoch 5
- **Val Macro F1:** 0.8243 (raw) → 0.8600 (after threshold tuning)
- **Device:** Apple MPS (M-series Mac)
- **Explainer:** GPT-4o-mini for natural language bias explanations

---

## 🏷️ Bias Labels

`GENDER` `RACIAL` `AGE` `DISABILITY` `RELIGIOUS` `SOCIOECONOMIC`
`NATIONALITY` `SEXUAL_ORIENTATION` `APPEARANCE` `STEREOTYPE`
`TOXICITY` `HATE_SPEECH` `POLITICAL` `MEDIA_FRAMING` `NO_BIAS`

---

## 🚀 Quick Start

```bash
git clone https://github.com/RohitMLE/biaslens.git
cd biaslens
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Copy model weights to outputs/best_model/best.pt
# Add OPENAI_API_KEY to .env

./start.sh   # starts API + tunnel + deploys UI automatically
```

---

## 📁 Project Structure

```
biaslens/
├── src/
│   ├── api/          # FastAPI app
│   ├── model.py      # DeBERTa model
│   ├── train.py      # Training script
│   ├── evaluate.py   # Evaluation
│   ├── explainer.py  # GPT-4o-mini explainer
│   └── predict.py    # Inference
├── biaslens-ui/      # React 18 + Vite frontend
├── configs/          # Model & training config
├── data/             # Train/val/test splits
├── outputs/          # Model checkpoints & thresholds
├── benchmark_gpt.py  # Benchmark vs GPT models
├── run_api.py        # API entry point
└── start.sh          # One-command startup script
```

---

## 📊 Run Benchmark

```bash
source .venv/bin/activate

# vs GPT-4 Turbo
python3 benchmark_gpt.py --model gpt-4-turbo --n 200

# vs GPT-4o
python3 benchmark_gpt.py --model gpt-4o --n 200

# DeBERTa only (free)
python3 benchmark_gpt.py --no-gpt
```
