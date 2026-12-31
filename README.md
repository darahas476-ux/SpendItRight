<p align="center">
  <img src="https://img.shields.io/badge/UDGAM_'27-EnCode_×_Live2.ai-1c1917" />
  <img src="https://img.shields.io/badge/Team-Auth2AI-7c3aed" />
  <img src="https://img.shields.io/badge/Live_Demo-Vercel-047857" />
  <img src="https://img.shields.io/badge/Ensemble_Log_MAE-0.4991-3f5c7a" />
  <img src="https://img.shields.io/badge/80%25_CQR_Coverage-79.6%25-0e9f8a" />
  <img src="https://img.shields.io/badge/License-Apache_2.0-b45309" />
</p>

# Spend It Right — Know Before You Spend

**UDGAM '27 · E-Cell IIT Guwahati · EnCode × Live2.ai · Built by Auth2AI**

- **Live Website:** https://spend-it-right-two.vercel.app/
- **Live Backend Health:** https://spenditright.onrender.com/health
- **Technical Report (5-Page PDF):** [`SpendItRight_Report.pdf`](./SpendItRight_Report.pdf)
- **Demo Video File:** [`demo.mp4`](./demo.mp4) (`1280×720`, `60 fps`, `8.26 MB`)
- **License:** [Apache-2.0](./LICENSE)

---

## 2-Minute Demo Video

VIDEO_DROP_HERE

https://github.com/user-attachments/assets/768a73bb-3432-4100-a4ff-6bf9ed18382f



<p align="center"><b>🔊 Sound ON for the full 2-minute experience!</b> · <a href="./demo.mp4">Download demo.mp4</a></p>

---

**Spend It Right** replaces filter-heavy creator search tools and static spreadsheets with one interactive campaign memo. A brand manager states a launch goal and budget in plain language; three trained ML agents, a mathematical integer optimizer, and a guarded Gemini orchestration layer allocate rupees with calibrated 80% uncertainty ranges, settle agent disagreements transparently, and re-optimize live on pushback.

## System Architecture

| Component | Role | Implementation |
| :--- | :--- | :--- |
| **1. Trend Scout** | Forecasts topic/category momentum | Complete-week category share Ridge forecaster (`46.2%` macro dir acc, up from `26.7%`) + **35 semantic micro-niches** (`MiniBatchKMeans` on `all-MiniLM-L6-v2`, `42.3%` active dir acc). Conservatively damped (`0.15x`). |
| **2. Influencer Intel** | Predicts creator views, 80% range, engagement & drivers | **3-family residual ensemble** (`45%` PyTorch GPU Multi-Quantile NN + `30%` LightGBM + `25%` CatBoost) with split-conformal 80% intervals (`q80 = 0.7799`) + LightGBM `like_rate` model + LightGBM SHAP drivers. |
| **3. Campaign Auditor** | Flags unusual engagement & scores brand fit | Train-only `IsolationForest` (`1,252` normal · `178` `review_recommended`; synthetic injection **`0.8629` ROC-AUC**, `78.0%` recall @ `10%` FPR) using neutral *"worth checking"* phrasing + Gemini & 8-vertical matching against `creator_topics.json`. |
| **Conflict Policy & MILP Optimizer** | Allocates budget & settles agent disagreements | `SciPy HiGHS` binary-slot MILP with diminishing returns (`gamma = [1.00, 0.88, 0.78]`), `28%` (`>=8L`) / `45%` (`<8L`) cap, smooth power-law simulated CPM pricing, greedy fallback, sticky `Pin`/`Drop`, and **`0.85x` trust + 1-post cap** on `80` rising+flagged conflict creators. |
| **Live Post Simulator** | Real-time title/format testing | `POST /api/simulate` runs live LightGBM views + engagement inference on custom sponsored titles (`Short` vs `Video`). |
| **Gemini Guardrails** | Conversational intake & safe summaries | `gemini-3.5-flash-lite` -> `gemini-3.8-flash` multi-key failover, user-turn intake, strict INR digit verifier, banned-word guard, locked CORS, and 45 req/min rate limiting. |

---

## Verified Validation Results

**Dataset & Privacy:** Kaggle `rsrishav/youtube-trending-video-dataset` (`IN_youtube_trending_data.csv`, strictly `< 2024-04-16`). **`59,955` cleaned posts** (`45,815` train / `14,140` unseen future test) across **`1,438` anonymized creators** (`Creator_XXXX`), giving **`58,517` modeled rows** (`prev_count >= 1`). Zero temporal overlap (`train <= 2023-07-25 15:24:40 UTC` < `test >= 2023-07-25 15:30:00 UTC`). `0` real names, `0` URLs, `0` `@handles`, `0` emails; all fees are labeled **Simulated**.

### Check 1 & 2A — Temporal Holdout (`n = 14,140` Unseen Future Posts)

| Model | Log MAE ↓ | Log RMSE ↓ | Spearman ↑ | Within 2x ↑ | Raw Views MAE ↓ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **3-Family Blend (PyTorch + LGB + CatBoost)** | **0.4991** | **0.7080** | **0.8465** | **75.5%** | **899,603** |
| 2-Model Blend (PyTorch + LightGBM) | 0.4991 | 0.7081 | 0.8462 | 75.5% | 896,319 |
| PyTorch GPU Multi-Quantile NN | 0.5089 | 0.7228 | 0.8374 | 74.9% | 907,392 |
| CatBoost (MAE) | 0.5113 | 0.7263 | 0.8393 | 74.9% | — |
| LightGBM (L1) | 0.5116 | 0.7272 | 0.8380 | 74.7% | 925,235 |
| Baseline A1: Recent 5-Post Mean | 0.5225 | 0.7508 | 0.8247 | 74.5% | 956,084 |
| Baseline A2: Recent 5-Post Median | 0.5377 | 0.7886 | 0.8100 | 73.3% | 1,002,087 |

### Check 2B & 3 — Same-Sample LLM Baseline (`n = 120`) & Calibration

| Check | Result |
| :--- | :--- |
| **Check 2B (`n = 120` saved run)** | 3-Family Ensemble **`0.5359` Log MAE / `0.8557` Spearman** vs Recent 5-Post Avg (`0.5781` / `0.8224`) vs Gemini 3.5 Flash-Lite (`0.5781` / `0.8224`, echoed moving average) |
| **Check 3 (80% CQR Calibration)** | **`79.6%`** per-post empirical coverage (`82.7%` at creator-mean level; PyTorch standalone `77.0%`) |
| **Engagement Rate Model** | Log MAE **`0.1671`** vs `0.1699` (`+1.6%`), Spearman **`0.8893`** vs `0.8875` |
| **Campaign Auditor Injection Test** | **`0.8629` ROC-AUC**, `78.0%` recall @ `10%` FPR (`150` normal vs `150` synthetic anomaly injections) |

### Check 4 — Simulated Budget Backtest & Ablation (`SciPy HiGHS`)

- **Uncapped ₹10L (PyTorch):** `182.79M` real views vs `164.36M` biggest-reach baseline (**`+11.2%`**).
- **Ablation Proof:** Replacing Influencer Intel predictions with flat averages shifts **`29.0%`** of the budget.
- **Smooth-CPM Diversified Serving Backtest (AI Co-Pilot vs Top-Reach Baseline):**
  - `₹4L`: `73.64M` vs `28.38M` (**`+159.5%`**) · `₹6L`: `108.00M` vs `23.83M` (**`+353.1%`**) · `₹8L`: `125.52M` vs `46.69M` (**`+168.8%`**)
  - `₹10L`: `141.96M` vs `77.95M` (**`+82.1%`**) · `₹12L`: `154.54M` vs `28.79M` (**`+436.8%`**) · `₹15L`: `161.42M` vs `49.48M` (**`+226.2%`**)

---

## Repository Structure

~~~~text
SpendItRight/
├── backend/                  # FastAPI server (main.py, optimizer.py, llm_copilot.py, simulator.py)
│   ├── tests/                # Automated pytest suite (test_api.py)
│   ├── scripts/              # Verification, topic extraction, & LLM baseline scripts
│   └── data/                 # Anonymized creator table & trained model artifacts
├── SpendItRight-frontend/    # React 19 + TypeScript + Tailwind v4 SPA (src/main.tsx, vercel.json)
├── training/                 # ML training pipeline notes & ml_upgrade_pack.py
├── demo.mp4                  # 2-minute 720p60 demo video (8.26 MB)
├── report.html               # 5-page printable technical report source
├── SpendItRight_Report.pdf   # Exported 5-page report
└── LICENSE                   # MIT License
~~~~

---

## Run & Verify Locally

### 1. Backend
~~~~bash
cd backend
pip install -r requirements.txt
# Add GEMINI_API_KEYS=your_google_ai_studio_key inside backend/.env
python -m pytest -v
uvicorn main:app --port 8000
~~~~

### 2. Frontend
~~~~bash
cd SpendItRight-frontend
npm install
npm run build
npm run dev
~~~~

---

## Honest Limitations & Data Attribution

- **Trending-only data:** Sourced from Kaggle's public [`rsrishav/youtube-trending-video-dataset`](https://www.kaggle.com/datasets/rsrishav/youtube-trending-video-dataset). Non-trending or flop uploads are absent, pushing predicted reach upward.
- **Snapshot metrics & missing followers:** Cumulative views at trending capture date (not fixed T+7d) and `0/1,438` subscriber counts (baseline proxies via pre-cutoff historical views).
- **Simulated pricing & unlabeled anomalies:** Power-law CPM fees approximate market pricing; Campaign Auditor flags prompt human review and are never accusations of bots or fraud.
- **Precomputed ensemble serving:** The 512MB production backend serves precomputed 3-family ensemble outputs for the roster while `/api/simulate` runs live LightGBM inference.

---

## Team & Contributions — Auth2AI

| Member | Role | Contributions |
| :--- | :--- | :--- |
| **[Darahas Thandra](https://www.linkedin.com/in/darahas-thandra-7a7029442)** · [GitHub](https://github.com/darahas476-ux) | **Project Creator & Lead Engineer** | Designed and built the end-to-end system: Kaggle data pipeline & anonymization (`59,955` posts, `1,438` creators), all three ML agents (**Trend Scout**, **Influencer Intel** 3-family PyTorch + LightGBM + CatBoost ensemble & split-conformal 80% calibration, **Campaign Auditor** IsolationForest & topic matching), SHAP drivers, `SciPy HiGHS` MILP optimizer & conflict policy, FastAPI backend with Gemini multi-key failover & guardrails, live LightGBM `/api/simulate` endpoint, React/TypeScript/Tailwind frontend, automated `pytest` & QA suite, cloud deployment (Render + Vercel), 5-page technical report, and 2-minute demo video. |
| **[Hasita Devaraju](https://www.linkedin.com/in/hasita-devaraju-82503542a/)** · [GitHub](https://github.com/hasitadevaraju27-eng) | **QA Testing & Product Review** | Conducted live end-to-end testing on the deployed web app, identified edge-case defects (plural budget parsing, cold-start fallback & timeout behavior, and cross-vertical brand relevance feedback on sample briefs), reviewed the 5-page report, and provided UX feedback for the final demo flow. |

---

## Attribution & Citation

Original project created, engineered, and maintained by **Darahas Thandra** (`github.com/darahas476-ux`).  
If you fork, adapt, or repost this repository, please keep this attribution, the `LICENSE`, the `NOTICE` file, and the original repository link intact:

> *Spend It Right — AI-Native Creator Campaign Co-Pilot*, by Darahas Thandra (Team Auth2AI), UDGAM '27 EnCode × Live2.ai, https://github.com/darahas476-ux/SpendItRight