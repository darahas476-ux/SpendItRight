# Spend It Right

**An AI-Native Co-Pilot for Planning Creator Campaigns Before Budget Is Spent**  
EnCode 2027 · UDGAM, IIT Guwahati × Live2.ai

[Live Application](https://spend-it-right-two.vercel.app/) · [API Health](https://spenditright.onrender.com/health) · [Technical Report (`SpendItRight_Report.pdf`)](./SpendItRight_Report.pdf) · [Automated Verification Suite](https://spend-it-right-two.vercel.app/?qa=1)

> **Operational Note:** The backend is deployed on Render's free tier. Following 15 minutes of inactivity, the first request may take ~20–30 seconds to wake up; subsequent requests respond normally.

---

## The Problem

When marketing teams plan a creator campaign, they usually commit budget *before* having a defensible forecast. Shortlists are assembled from search filters, follower counts, and past intuition — leaving teams exposed to two predictable failures: overpaying for channels whose recent performance is already cooling, and discovering unusual engagement swings only after a campaign goes live.

**Spend It Right** approaches this as a decision-support problem rather than a discovery dashboard. A brand manager describes a launch goal in plain language; three specialized agents evaluate momentum, expected performance, and risk; a mathematical optimizer turns those signals into a diversified rupee allocation with calibrated 80% uncertainty bands; and the manager can interrogate, override, or stress-test every choice in conversation before approving spend.

---

## Engineering Story: What Changed After Testing

Building something credible meant letting validation and real teammate testing break our early assumptions:

- **Eliminating silent leakage and boundary artifacts:** Our earliest trend forecaster looked inaccurate largely because the final week of the training cutoff was incomplete. Dropping partial weeks and separating train/test strictly by timestamp raised category direction accuracy from 26.7% to 46.2% (42.3% across 35 micro-niches) — still noisy enough that we explicitly damped trend influence to `0.15x` so short-term hype never overrides reliable historical baselines.
- **Fixing a pricing cliff:** An initial simulated fee cap at ₹3.5L created artificial cliffs between budgets (even underperforming at ₹4L). Replacing it with a smooth power-law CPM curve built strictly from pre-cutoff medians produced consistent scaling and positive lifts across every tested budget tier from ₹4L to ₹15L.
- **Catching silent failure in teammate QA:** During end-to-end testing, cold-start timeouts quietly fell back to a small static sample pool, making unrelated campaigns appear identical. We removed silent fallbacks altogether in favor of explicit retry states, added creator-level topic profiles (`creator_topics.json`) paired with dynamic brief-to-category mapping, and introduced server-side constraint persistence so pinning or dropping a creator sticks across subsequent budget edits.
- **Zero-invention orchestration:** Rather than letting an LLM invent budgets, view counts, or risk claims, every numerical figure is produced by trained ML models and the MILP solver. The language layer is constrained by an exact INR digit guard, banned-word filters, and structured UI widgets.

---

## System Architecture

| Component | Approach | Role in the Plan |
| :--- | :--- | :--- |
| **Trend Scout** | Complete-week category Ridge forecaster + MiniBatchKMeans (35 semantic micro-niches) | Estimates topic momentum; damped to `0.15x` to protect against viral noise |
| **Influencer Intel** | 45% PyTorch GPU Multi-Quantile NN (`all-MiniLM-L6-v2`) + 30% LightGBM (L1) + 25% CatBoost (MAE) + LightGBM `like_rate` model | Forecasts expected views, calibrated 80% CQR intervals, engagement %, and SHAP residual drivers |
| **Campaign Auditor** | Train-only `IsolationForest` (8 behavioral metrics) + brief-to-topic alignment (`creator_topics.json` + LLM category mapper) | Flags statistical variance for manual review in neutral language and filters off-topic channels |
| **Disagreement Policy & Optimizer** | SciPy HiGHS binary-slot MILP (`28%`/`45%` cap, diminishing returns `gamma = [1.00, 0.88, 0.78]`, `0.85x` trust weight & 1-post cap on flagged rising creators) | Balances reach, engagement, diversification, and risk; surfaces agent disagreements transparently |
| **Live Post Simulator** | `POST /api/simulate` (LightGBM views + engagement) | Runs real-time inference on proposed sponsored titles and video durations |
| **Conversational Orchestrator** | `gemini-3.5-flash-lite` (multi-key failover, INR digit guard, tone guard) | Handles multi-turn intake, revision intent, and declarative chart widgets (`budget_split`, `reach_bars`, `trend_bars`, `budget_diff`) |

---

## Guided Walkthrough

1. **Multi-turn briefing:** Start with `Hi`, then describe a launch such as *"We are launching a sunscreen for college students"*, and confirm budget and objective (*"₹10 lakh, maximize views"*).
2. **Governance and revision:** Inspect the Agent Disagreement banner (optionally click **Test 1 post**), **Pin** or **Drop** any creator directly on the card, and adjust the budget slider to **₹6,00,000** to verify constraint persistence and the **Before vs After** comparison chart.
3. **Explainability and live inference:** Click any creator card to expand LightGBM SHAP residual drivers, select **Why not** for side-by-side trade-off comparisons against skipped alternatives, or open **Simulate post** to compare a 45-second Short (*"Best Matte Sunscreen Under ₹500?!"*) against an 8-minute video.
4. **Verification:** Open [/?qa=1](https://spend-it-right-two.vercel.app/?qa=1) and run **QA verify → Run all 8 checks** to execute live end-to-end assertions against the deployed API.

---

## Validation & Benchmarks

All evaluations use a strict, zero-overlap temporal holdout on Kaggle's `rsrishav/youtube-trending-video-dataset` (`IN_youtube_trending_data.csv`, continuous block `< 2024-04-16`): **59,955 cleaned posts** (**58,517 modeled** with `prev_count >= 1`) across **1,438 anonymized creators**.

- **Training window:** `<= 2023-07-25 15:24:40 UTC` (45,815 posts)
- **Test window:** `>= 2023-07-25 15:30:00 UTC` (14,140 unseen future posts)

### Full Temporal Holdout (`n = 14,140`)

| Model | Log MAE ↓ | Log RMSE ↓ | Spearman ↑ | Within 2× ↑ | Raw Views MAE ↓ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **3-Family Blend (PyTorch + LightGBM + CatBoost)** | **0.4991** | **0.7080** | **0.8465** | **75.5%** | **899,603** |
| PyTorch GPU Multi-Quantile NN | 0.5089 | 0.7228 | 0.8374 | 74.9% | 907,392 |
| CatBoost (MAE) | 0.5113 | 0.7263 | 0.8393 | 74.9% | — |
| LightGBM (L1) | 0.5116 | 0.7272 | 0.8380 | 74.7% | 925,235 |
| Baseline A1: Recent 5-Post Mean | 0.5225 | 0.7508 | 0.8247 | 74.5% | 956,084 |
| Baseline A2: Recent 5-Post Median | 0.5377 | 0.7886 | 0.8100 | 73.3% | 1,002,087 |

### Same-Sample LLM Baseline (`n = 120` unseen future posts)

| Predictor | Log MAE ↓ | Spearman ↑ |
| :--- | :---: | :---: |
| **3-Family Ensemble** | **0.5359** | **0.8557** |
| Baseline A: Recent 5-Post Average | 0.5781 | 0.8224 |
| Baseline B: Gemini 3.5 Flash-Lite Estimate | 0.5781 | 0.8224 |

### Calibration, Auxiliary Agents & Portfolio Backtest

- **Uncertainty calibration (80% CQR):** **79.6%** empirical coverage (`q80 = 0.7799`).
- **Engagement rate model (LightGBM):** Spearman **0.8893**, Log MAE `0.1671` vs `0.1699` recent-average baseline.
- **Campaign Auditor (synthetic spike injection):** ROC-AUC **0.8629** (`78.0%` recall at `10%` FPR).
- **Trend Scout:** `42.3%` 3-class direction accuracy across 35 micro-niches (intentionally damped to `0.15x`).
- **Portfolio backtest & ablation:** Uncapped ₹10L allocation delivered **182.79M** actual unseen views vs **164.36M** for the highest-reach baseline (**+11.2%**). Under diversified smooth-CPM serving pricing, the optimizer outperformed the baseline at ₹4L (**+159.5%**), ₹6L (**+353.1%**), ₹8L (**+168.8%**), ₹10L (**+82.1%**), ₹12L (**+436.8%**), and ₹15L (**+226.2%**). Replacing Influencer Intel forecasts with flat historical averages shifts **29.0%** of the budget.

---

## Limitations, Ethics & Privacy

- **Trending-only source data:** The dataset captures videos that reached trending, omitting non-trending uploads and subscriber counts (`0/1,438` non-null).
- **Simulated pricing:** Fees follow a deterministic power-law CPM model derived from pre-cutoff medians and are labeled **Simulated** throughout the interface and report.
- **Snapshot metrics:** Engagement and view counts reflect trending capture timestamps rather than fixed T+7d horizons.
- **Privacy and responsible language:** Channels are strictly anonymized (`Creator_XXXX`) with zero real names, URLs, `@handles`, or emails. Anomaly flags indicate statistical variance worth human review — never accusations of fraud or automated activity.
- **Planned next steps:** Non-trending YouTube Data API ingestion, fixed T+7d performance tracking, persisted approval logs with brief export, and multimodal thumbnail/video embeddings.

---

## Repository Structure

    SpendItRight/
    ├── backend/                # FastAPI service, optimizer, orchestrator, live simulator
    │   ├── data/artifacts/     # Precomputed predictions, SHAP drivers, topic & feature profiles
    │   ├── scripts/            # Artifact generation & verification utilities
    │   └── tests/              # Automated pytest suite
    ├── SpendItRight-frontend/  # React 19, TypeScript, Vite, Tailwind v4 client
    ├── training/               # Training documentation and local upgrade pipeline
    ├── report.html             # Print-ready 5-page technical report source
    └── SpendItRight_Report.pdf

## Local Development

    # Backend
    cd backend
    pip install -r requirements.txt
    # Create backend/.env containing GEMINI_API_KEYS=<your_key>
    uvicorn main:app --port 8000

    # Backend tests
    cd backend
    python -m pytest -v

    # Frontend
    cd SpendItRight-frontend
    npm install
    npm run dev

Security defaults: CORS restricted to the production Vercel origin and localhost, per-IP rate limiting (`45 req/min` on `/api/*`), and sanitized `/health` responses omitting key metadata.