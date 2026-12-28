# Spend It Right — AI-Native Creator Campaign Co-Pilot

> **EnCode 2027 (UDGAM, IIT Guwahati) x Live2.ai**
> Plan where your creator budget goes *before* money is spent — powered by 3 trained ML agents, a SciPy HiGHS MILP optimizer, and a zero-hallucination Gemini orchestration layer.

- **Live Web App:** https://spend-it-right-two.vercel.app/
- **API Health:** https://spenditright.onrender.com/health
- **Live QA Suite:** https://spend-it-right-two.vercel.app/?qa=1 *(click **QA verify -> Run all 8 checks**)*
- **Technical Report:** `SpendItRight_Report.pdf` *(5 pages)*

> **Note for Judges (Cold Start):** The backend runs on Render's free tier. After 15 min of inactivity, the **first request may take ~20-30 seconds** to wake up; subsequent responses are fast.

## Try These 3 Judge Prompts First

1. **Multi-turn intake:** `Hi` -> `We are launching a sunscreen for college students` -> `₹10 lakh, maximize views`
2. **Conflict & sticky constraints:** Click **`Test 1 post`** in the Agent Disagreement banner -> click **`Pin`** / **`Drop`** -> drag the budget slider to **`₹6,00,000`** -> watch constraints persist with a live **Before vs After** diff.
3. **Live LightGBM inference:** Click **`Simulate post`** on any creator card and compare a 45s Short (`Best Matte Sunscreen Under ₹500?!`) vs an 8-min video.

## Architecture

| Component | Model / Method | Output |
| :--- | :--- | :--- |
| **Trend Scout v3** | Complete-week category Ridge + MiniBatchKMeans (35 micro-niches) | Topic momentum (damped `0.15x`) |
| **Influencer Intel** | 45% PyTorch GPU Multi-Quantile NN + 30% LightGBM (L1) + 25% CatBoost (MAE) + LightGBM `like_rate` | Predicted views, **80% CQR range**, engagement %, SHAP drivers |
| **Campaign Auditor v2** | Train-only `IsolationForest` + topic alignment (`creator_topics.json` + Gemini brief mapper) | Neutral `normal` / `review_recommended` flags, off-topic filtering |
| **Optimizer** | SciPy HiGHS binary-slot MILP (`28%`/`45%` cap, `gamma=[1.00, 0.88, 0.78]`, `0.85x` trust & 1-post cap on flagged rising creators) | Diversified ₹ allocation + view-weighted like rate |
| **Live Simulator** | `POST /api/simulate` (LightGBM views + engagement) | Real-time predictions for custom titles & durations |
| **Orchestrator** | `gemini-3.5-flash-lite` (multi-key failover, INR digit guard, banned-word filter) | Conversational steering + native chart widgets |

Every rupee, view band, and engagement rate comes from ML/MILP — never invented by the LLM. API failures show a real **Retry** banner instead of silent mock output.

## Verified Benchmarks (Strict Temporal Holdout)

- **Data:** Kaggle `rsrishav/youtube-trending-video-dataset` (`IN_youtube_trending_data.csv`, `< 2024-04-16`) -> **59,955 cleaned posts** (**58,517 modeled**, `prev_count >= 1`) across **1,438 anonymized creators** (`Creator_XXXX`).
- **Split:** Train `<= 2023-07-25 15:24:40 UTC` | Test `>= 2023-07-25 15:30:00 UTC` (**14,140 unseen future posts**).

### Check 1 & 2A — Full Holdout (`n = 14,140`)
| Model | Log MAE | Log RMSE | Spearman | Within 2x | Raw MAE |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **3-Family Blend (PyTorch + LGB + CB)** | **0.4991** | **0.7080** | **0.8465** | **75.5%** | **899,603** |
| PyTorch GPU Multi-Quantile NN | 0.5089 | 0.7228 | 0.8374 | 74.9% | 907,392 |
| CatBoost (MAE) | 0.5113 | 0.7263 | 0.8393 | 74.9% | — |
| LightGBM (L1) | 0.5116 | 0.7272 | 0.8380 | 74.7% | 925,235 |
| Baseline A1: Recent 5-Post Mean | 0.5225 | 0.7508 | 0.8247 | 74.5% | 956,084 |
| Baseline A2: Recent 5-Post Median | 0.5377 | 0.7886 | 0.8100 | 73.3% | 1,002,087 |

### Check 2B — Same-Sample LLM Baseline (`n = 120`)
| Predictor | Log MAE | Spearman |
| :--- | :---: | :---: |
| **Our 3-Model Ensemble** | **0.5359** | **0.8557** |
| Baseline A: Recent 5-Post Avg | 0.5781 | 0.8224 |
| Baseline B: Gemini 3.5 Flash-Lite Guess | 0.5781 | 0.8224 |

### Check 3 & 4 — Calibration, Auxiliary Agents & Backtest
- **80% CQR Coverage:** `79.6%` (`q80 = 0.7799`).
- **Engagement Model:** Spearman `0.8893`, Log MAE `0.1671` vs `0.1699`.
- **Campaign Auditor (synthetic injection):** ROC-AUC `0.8629` (`78.0%` recall @ 10% FPR).
- **Trend Scout v3:** `42.3%` 3-class direction accuracy (damped to `0.15x`).
- **Backtest & Ablation:** Uncapped ₹10L delivered `182.79M` vs `164.36M` top-reach baseline (`+11.2%`); smooth-CPM diversified optimizer lifts ₹4L (`+159.5%`), ₹6L (`+353.1%`), ₹8L (`+168.8%`), ₹10L (`+82.1%`), ₹12L (`+436.8%`), ₹15L (`+226.2%`). Ablation shifts `29.0%` of budget without Influencer Intel.

## Honest Limitations & Privacy

- Trending-only CSV (non-trending uploads absent; subscriber counts `0/1,438`).
- Simulated power-law CPM pricing labeled **Simulated** everywhere.
- Snapshot metrics at trending capture dates (not fixed T+7d).
- `Creator_XXXX` anonymization (`0` real names, URLs, `@handles`, or emails). Flags prompt human review, never accusations.
- Phase 2 roadmap: non-trending YouTube Data API ingestion, T+7d tracking, multimodal video/thumbnail embeddings.

## Run Locally

    cd backend && pip install -r requirements.txt
    # add GEMINI_API_KEYS=your_key to backend/.env
    uvicorn main:app --port 8000

    cd backend && python -m pytest -v

    cd SpendItRight-frontend && npm install && npm run dev

*(CORS locked to Vercel + localhost; 45 req/min/IP rate limit on `/api/*`; `/health` omits sensitive key metadata.)*