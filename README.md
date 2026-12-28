# Spend It Right

**Plan a creator campaign and see the likely range of results before you spend.**  
EnCode 2027 · UDGAM, IIT Guwahati × Live2.ai

[Live app](https://spend-it-right-two.vercel.app/) · [API health](https://spenditright.onrender.com/health) · [Technical report](./SpendItRight_Report.pdf) · [Live checks](https://spend-it-right-two.vercel.app/?qa=1)

> The backend runs on Render's free tier. After 15 minutes of inactivity, the first request may take 20–30 seconds.

---

## The problem

Marketing teams often commit a creator budget before they have a defensible forecast. Shortlists come from search filters, follower counts and intuition, so teams can overpay for channels that are cooling off, or notice unusual engagement swings only after launch.

With Spend It Right, a brand manager describes a launch in plain language. Three agents assess momentum, expected performance and risk. An optimizer turns those signals into a rupee allocation with 80% uncertainty ranges, and the manager can question or override any choice before approving it.

---

## Try it

1. **Brief it.** Say `Hi`, then *"We are launching a sunscreen for college students"*, then *"₹10 lakh, maximize views"*.
2. **Change it.** Pin or drop a creator, then cut the budget to ₹6,00,000. Your choices stay, and a before-and-after chart shows what moved.
3. **Challenge it.** Open a creator card to see what drove the forecast, pick **Why not** for a skipped creator, or use **Simulate post** to compare a Short with an 8-minute video.
4. **Check it.** Open [/?qa=1](https://spend-it-right-two.vercel.app/?qa=1) and choose **QA verify → Run all 8 checks**.

---

## How it works

| Part | Approach | What it does |
| :--- | :--- | :--- |
| **Trend Scout** | Complete-week category Ridge forecaster + MiniBatchKMeans (35 micro-niches) | Estimates topic momentum, weighted at only `0.15x` |
| **Influencer Intel** | 45% PyTorch multi-quantile NN (`all-MiniLM-L6-v2`) + 30% LightGBM + 25% CatBoost, plus a LightGBM like-rate model | Forecasts views, 80% intervals, engagement and SHAP drivers |
| **Campaign Auditor** | `IsolationForest` on 8 behavioral metrics, trained on training data only, plus topic matching | Flags unusual variance for review and filters off-topic channels |
| **Optimizer** | SciPy HiGHS MILP with a `28%`/`45%` per-creator cap and diminishing returns `[1.00, 0.88, 0.78]` | Allocates the budget; flagged rising creators get one post at `0.85x` trust |
| **Post simulator** | `POST /api/simulate` | Predicts views and engagement for a proposed title and duration |
| **Conversation** | `gemini-3.5-flash-lite` with rupee-figure and tone guards | Handles the briefing, revisions and charts |

Forecasts come from the trained models and allocations from the optimizer. The language model is there to talk, not to make up numbers.

---

## What testing changed

- **Trend forecasting:** the last training week was incomplete. Dropping partial weeks and splitting strictly by time raised category direction accuracy from 26.7% to 46.2% (three classes). On the finer 35 micro-niches it is 42.3%, which is still noisy, so trend has little influence on the plan.
- **Pricing:** a ₹3.5L fee cap caused a cliff between budget levels. A smooth power-law cost curve, built from pre-cutoff medians, removed it.
- **Silent fallbacks:** cold-start timeouts quietly switched to a small sample pool, so unrelated campaigns looked identical. The app now shows a retry state, and the sample demo is opt-in and labeled.
- **Sticky choices:** pins and drops are now kept on the server across later budget edits.

---

## Results

Data: `IN_youtube_trending_data.csv` from Kaggle's `rsrishav/youtube-trending-video-dataset`, continuous block before 2024-04-16. It has **59,955 cleaned posts** from **1,438 anonymized creators**, of which **58,517** have at least one earlier post and are modeled.

The split is strictly by time: 45,815 cleaned posts up to `2023-07-25 15:24:40 UTC` for training, and 14,140 from `15:30:00 UTC` onward for testing.

### Full test set (`n = 14,140`)

| Model | Log MAE ↓ | Log RMSE ↓ | Spearman ↑ | Within 2× ↑ | Views MAE ↓ |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **3-model blend** | **0.4991** | **0.7080** | **0.8465** | **75.5%** | **899,603** |
| PyTorch multi-quantile NN | 0.5089 | 0.7228 | 0.8374 | 74.9% | 907,392 |
| CatBoost (MAE) | 0.5113 | 0.7263 | 0.8393 | 74.9% | — |
| LightGBM (L1) | 0.5116 | 0.7272 | 0.8380 | 74.7% | 925,235 |
| Recent 5-post mean | 0.5225 | 0.7508 | 0.8247 | 74.5% | 956,084 |
| Recent 5-post median | 0.5377 | 0.7886 | 0.8100 | 73.3% | 1,002,087 |

### LLM comparison (`n = 120`, same posts for all)

| Predictor | Log MAE ↓ | Spearman ↑ |
| :--- | :---: | :---: |
| **3-model blend** | **0.5359** | **0.8557** |
| Recent 5-post average | 0.5781 | 0.8224 |
| Gemini 3.5 Flash-Lite estimate | 0.5781 | 0.8224 |

The last two rows are identical. We have not yet confirmed why, so do not read the Gemini row as an independent baseline.

### Portfolio backtest

With no per-creator cap, a ₹10L allocation reached **182.79M** actual views on unseen posts, against **164.36M** for picking the highest-reach creators (**+11.2%**).

With diversification and simulated smooth pricing, the lift over that baseline varied widely by budget:

| Budget | ₹4L | ₹6L | ₹8L | ₹10L | ₹12L | ₹15L |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Lift | +159.5% | +353.1% | +168.8% | +82.1% | +436.8% | +226.2% |

These depend on simulated prices, so treat them as a test of the optimizer, not a promise of campaign performance.

### Other checks

- **80% interval coverage:** 79.6% (`q80 = 0.7799`).
- **Like-rate model:** Spearman 0.8893; MAE 0.1671 against 0.1699 for the recent average.
- **Auditor on injected spikes:** ROC-AUC 0.8629; 78.0% recall at a 10% false-positive rate.
- **Ablation:** replacing forecasts with flat historical averages moves 29.0% of the budget.

---

## Limits, ethics and privacy

- The data covers only trending videos, with no non-trending uploads or subscriber counts.
- All fees are simulated and labeled as such.
- Views and engagement are snapshots from when a video trended, not measured at a fixed age.
- Creators appear only as `Creator_XXXX`, with no names, URLs, handles or emails.
- A review flag means unusual variance worth a human look. It is never an accusation.

**Next:** non-trending data, 7-day performance tracking, saved approval logs and thumbnail/video embeddings.

---

## Run it locally

```bash
# Backend (first create backend/.env with GEMINI_API_KEYS=<your_key>)
cd backend
pip install -r requirements.txt
uvicorn main:app --port 8000

# Backend tests
python -m pytest -v
```

```bash
# Frontend (in a second terminal, from the project root)
cd SpendItRight-frontend
npm install
npm run dev
```

The frontend calls `http://localhost:8000` by default. Set `VITE_API_URL` to use another backend.

CORS is limited to the production Vercel origin and localhost, `/api/*` allows 45 requests per minute per IP, and `/health` exposes no key details.

## Repository layout

```
SpendItRight/
├── backend/                 # API, optimizer, conversation, simulator
│   ├── data/artifacts/      # Precomputed predictions and profiles
│   ├── scripts/             # Artifact generation and checks
│   └── tests/               # pytest suite
├── SpendItRight-frontend/   # React 19, TypeScript, Vite, Tailwind v4
├── training/                # Training notes and pipeline
├── report.html              # Report source
└── SpendItRight_Report.pdf
```