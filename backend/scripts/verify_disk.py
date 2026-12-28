import os, json, pandas as pd
from optimizer import CampaignEngine

fp = pd.read_csv('data/final_posts.csv')
fc = pd.read_csv('data/final_creators.csv')
um = json.load(open('data/artifacts/upgrade_metrics.json'))
lb = json.load(open('data/artifacts/llm_baseline_results.json'))
ens = pd.read_csv('data/artifacts/ensemble3_test_predictions.csv')

urls = sum(fp[c].fillna('').str.contains(r'(?i)https?://|www\.', regex=True).sum() for c in ['title','description','tags'])
ats  = sum(fp[c].fillna('').str.contains(r'@\w+', regex=True).sum() for c in ['title','description','tags'])

tr_max = fp.loc[fp['split'] == 'train', 'published_at'].max()
te_min = fp.loc[fp['split'] == 'test',  'published_at'].min()

bv = um['benchmark_views']
print('=== HARD DISK EVIDENCE ===')
print(f"1. Real posts on disk      : {len(fp):,} | Creators: {len(fc):,}")
print(f"2. Unseen test predictions : {len(ens):,} rows")
print(f"3. Strict date gap OK?     : {tr_max < te_min} ({tr_max} < {te_min})")
print(f"4. Privacy leaks (URL/@)   : {urls} URLs, {ats} @handles")
print(f"5. 3-Model Ensemble MAE    : {bv['blend_3_pt_lgb_cb']['log_mae']} vs Baseline {bv['recent_5_mean']['log_mae']}")
print(f"6. 80% CQR real coverage   : {bv['blend_3_80_coverage_pct']}%")
print(f"7. Auditor Injection AUC   : {um['auditor_synthetic_injection']['roc_auc']}")
print(f"8. LLM Baseline B (n={lb['n_posts']})  : Ens {lb['our_3model_ensemble']['log_mae']} vs Avg {lb['recent_avg']['log_mae']} vs Gemini {lb['llm_gemini_guess']['log_mae']}")

e = CampaignEngine()
cf = e.pool[(e.pool['audit_status'] == 'review_recommended') & (e.pool['trend_score'] > 0.03)].sort_values('pred_mid', ascending=False)
print(f"9. Real conflict creators  : {len(cf)}")
for r in cf[['creator_id','category','niche_name','trend_score','simulated_price_inr']].head(5).to_dict('records'):
    print('   ', r)
print('10. Artifact files         :', sorted(os.listdir('data/artifacts')))
