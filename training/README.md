# ML Training & Reproducibility Pipeline

1. **Kaggle Stage (`kaggle_pipeline_summary.md` / Kaggle GPU T4):**
   - Source: Kaggle `rsrishav/youtube-trending-video-dataset` (`IN_youtube_trending_data.csv`, strictly `< 2024-04-16`).
   - Deduplicates by `video_id`, anonymizes channels (`Creator_XXXX`), strips URLs/@handles/emails, enforces 80/20 temporal split (`train <= 2023-07-25 15:24:40 UTC` < `test >= 2023-07-25 15:30:00 UTC`), computes leak-free pre-cutoff medians.
   - Trains:
     - **Trend Scout v2:** Complete-week category share Ridge forecaster (dropped partial cutoff boundary week).
     - **Influencer Intel (PyTorch GPU):** `all-MiniLM-L6-v2` 384-d embeddings + creator/category embeddings + 22 causal `shift(1)` features, non-crossing Multi-Quantile Pinball Loss + Split Conformal 80% calibration (`val_cal`).
     - **LightGBM (L1)** baseline + **50/50 Blend**.
     - **Campaign Auditor:** Train-only `IsolationForest` (`contamination=0.10`) + creator brand centroid embeddings.

2. **Local Upgrade Stage (`training/ml_upgrade_pack.py`):**
   - Adds **CatBoost (MAE)** for the **3-family ensemble** (45% PyTorch + 30% LightGBM + 25% CatBoost → `0.4991` Log MAE, `79.6%` 80% coverage).
   - Trains **LightGBM Engagement Rate (`like_rate %`)** predictor (`0.8893` Spearman).
   - Extracts **LightGBM SHAP** feature drivers for all 1,438 creators.
   - Builds **Trend Scout v3** (`MiniBatchKMeans` 35 semantic micro-niches).
   - Validates Campaign Auditor via **synthetic anomaly injection** (`0.8629` ROC-AUC, `78.0%` recall @ 10% FPR).

3. **Artifact Prep Scripts (`backend/scripts/`):**
   - `build_creator_topics.py` → builds `creator_topics.json` (scrubbed top 15 train keywords/creator).
   - `build_latest_features.py` → builds `creator_latest_features.json` for live `/api/simulate`.
   - `run_llm_baseline.py` → runs Baseline B Gemini comparison (`n=120`, `0.5359` vs `0.5781`).
