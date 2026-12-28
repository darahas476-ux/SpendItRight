# Spend It Right — AI-Native Creator Campaign Co-Pilot
> UDGAM '27 · E-Cell IIT Guwahati · EnCode x Live2.ai

- **Live Website:** https://spend-it-right-two.vercel.app/
- **Live Backend API:** https://spenditright.onrender.com/health
- **GitHub Repo:** https://github.com/darahas476-ux/SpendItRight

## Architecture
- **Trend Scout v3:** Complete-week category share Ridge forecaster + 35 semantic micro-niches (MiniBatchKMeans on all-MiniLM-L6-v2). Damped 0.15x (active dir acc 42.3%; category v2 46.2%).
- **Influencer Intel:** 3-family residual ensemble (45% PyTorch GPU Multi-Quantile NN + 30% LightGBM + 25% CatBoost) + LightGBM engagement model + SHAP drivers + split-conformal 80% intervals.
- **Campaign Auditor v2:** IsolationForest anomaly triage (ROC-AUC 0.8629, 78.0% recall @ 10% FPR on synthetic injected spikes) with neutral wording + brand-relevance gating.
- **Optimizer (SciPy HiGHS MILP):** 80 conflict creators capped to 1 test post (0.85x trust), diminishing returns [1.00, 0.88, 0.78], smooth power-law simulated CPM, cap 28% (>=8L) / 45% (<8L).
- **LLM Guard (gemini-3.5-flash-lite, multi-key failover):** User-turn intake, intent parsing, INR digit guard, banned-word guard, inline declarative chart widgets.

## Verified Metrics (Zero-Overlap Split · 14,140 Unseen Future Posts)
- Dataset: Kaggle rsrishav/youtube-trending-video-dataset (IN_youtube_trending_data.csv, < 2024-04-16). 59,955 cleaned -> 58,517 modeled, 1,438 anonymized creators. 0 URLs, 0 @handles, 0 emails, 0 raw names.
- Views (n=14,140): Ensemble Log MAE 0.4991 (RMSE 0.7080, Spearman 0.8465, Within 2x 75.5%) vs PyTorch 0.5089, CatBoost 0.5113, LightGBM 0.5116, Recent 5-Mean 0.5225, Recent 5-Median 0.5377.
- LLM Baseline B (n=39): Ensemble 0.6738 vs Recent Avg 0.6983 vs Gemini Guess 0.7024.
- 80% CQR Coverage: 79.6% (q80=0.7799). Engagement: Log MAE 0.1671 vs 0.1699, Spearman 0.8893.
- Smooth-CPM Backtest (AI vs Top-Reach): 4L 73.64M vs 28.38M (+159.5%), 6L 108.00M vs 23.83M (+353.1%), 8L 125.52M vs 46.69M (+168.8%), 10L 141.96M vs 77.95M (+82.1%), 12L 154.54M vs 28.79M (+436.8%), 15L 161.42M vs 49.48M (+226.2%).
- Uncapped 10L: 182.79M vs 164.36M (+11.2%). Ablation: 29.0% budget shifts without Influencer Intel.

## Run Locally
- Backend: cd backend && pip install -r requirements.txt && uvicorn main:app --port 8000 (set GEMINI_API_KEYS in backend/.env)
- Frontend: cd SpendItRight-frontend && npm install && npm run dev
- Checks: cd backend && python verify_disk.py && python recheck_p0.py && python test_agents.py

## Honest Limits
Trending-only dataset (selection bias, snapshot counts, no subscriber counts: 0/1,438). Fees are simulated from pre-cutoff medians. No ground-truth fraud labels; audit flags are neutral review prompts.